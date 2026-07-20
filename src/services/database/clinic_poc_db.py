from datetime import date, datetime, time, timedelta, timezone
import re
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, create_engine, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker, Session

from src.schema.clinic_poc_models import (
    Base,
    Patient,
    Appointment,
    MessageOutbox,
    Reminder,
    PatientCategory,
    VisitType,
    AppointmentStatus,
    SourceChannel,
    ReminderType,
    PatientResponse,
    OutboxMessageStatus,
    OutboxMessageType,
)


class SlotUnavailableError(ValueError):
    """Raised when an appointment slot is outside clinic hours or already booked."""


class InvalidAppointmentTransitionError(ValueError):
    """Raised when an appointment cannot move to the requested state."""


class InvalidBookingDetailsError(ValueError):
    """Raised when the booking details cannot be safely persisted."""


# Windows virtual environments do not always ship the IANA timezone database.
# Prefer Cairo's DST-aware timezone, but fall back to the server's configured
# local timezone so booking validation never prevents the application from
# starting. Production should run with its host timezone set to Africa/Cairo.
try:
    CLINIC_TIMEZONE = ZoneInfo("Africa/Cairo")
except ZoneInfoNotFoundError:
    CLINIC_TIMEZONE = datetime.now().astimezone().tzinfo or timezone.utc
EGYPTIAN_PHONE_PATTERN = re.compile(r"^(?:\+20|0020|0)1[0125]\d{8}$")
ARABIC_DIGIT_TRANSLATION = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class ClinicDatabase:
    def __init__(self, database_url: str = "sqlite:///clinic_poc.db", echo: bool = False):
        self.engine = create_engine(database_url, echo=echo)
        Base.metadata.create_all(bind=self.engine)
        self._ensure_active_slot_unique_index()
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.session: Session = self.SessionLocal()

    def _ensure_active_slot_unique_index(self) -> None:
        """Add the slot constraint for databases created before this schema change."""
        if self.engine.dialect.name != "sqlite":
            return

        with self.engine.begin() as connection:
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_active_appointment_slot "
                    "ON appointments (preferred_date_time) "
                    "WHERE status IN ('pending', 'confirmed', 'rescheduled')"
                )
            )

    def close(self):
        self.session.close()

    # ---------------- Patients ----------------

    def create_patient(
        self,
        name: str,
        phone: str,
        category: PatientCategory = PatientCategory.new,
    ) -> Patient:
        patient = Patient(name=name, phone=phone, category=category)
        self.session.add(patient)
        self.session.commit()
        self.session.refresh(patient)
        return patient

    def get_patient(self, patient_id: int) -> Optional[Patient]:
        return self.session.get(Patient, patient_id)

    def get_patient_by_phone(self, phone: str) -> Optional[Patient]:
        return self.session.query(Patient).filter(Patient.phone == phone).first()

    def list_patients(self, risk_only: bool = False) -> List[Patient]:
        query = self.session.query(Patient)
        if risk_only:
            query = query.filter(Patient.risk_flag.is_(True))
        return query.all()

    def update_patient(self, patient_id: int, **fields) -> Optional[Patient]:
        patient = self.get_patient(patient_id)
        if not patient:
            return None
        for key, value in fields.items():
            setattr(patient, key, value)
        self.session.commit()
        self.session.refresh(patient)
        return patient

    def increment_no_show(self, patient_id: int, risk_threshold: int = 2) -> Optional[Patient]:
        patient = self.get_patient(patient_id)
        if not patient:
            return None
        patient.no_show_count += 1
        if patient.no_show_count >= risk_threshold:
            patient.risk_flag = True
        self.session.commit()
        self.session.refresh(patient)
        return patient

    def delete_patient(self, patient_id: int) -> bool:
        patient = self.get_patient(patient_id)
        if not patient:
            return False
        self.session.delete(patient)
        self.session.commit()
        return True

    # ---------------- Appointments ----------------

    def create_appointment(
        self,
        patient_name: str,
        phone_number: str,
        visit_type: str | VisitType,
        preferred_date_time: str | datetime,
        *,
        source_channel: SourceChannel = SourceChannel.ai_clinic,
        notes: Optional[str] = None,
        status: AppointmentStatus = AppointmentStatus.pending,
    ) -> Appointment:
        """Atomically reserve one available appointment slot.

        The database unique index is the final concurrency guard: even if two
        requests pass an availability check at the same time, only one booking
        can commit.
        """
        patient_name = self._validate_patient_name(patient_name)
        phone_number = self._normalize_phone_number(phone_number)
        visit_type = self._validate_visit_type(visit_type)
        scheduled_at = self._parse_datetime(preferred_date_time)
        if not self._is_clinic_slot(scheduled_at):
            raise SlotUnavailableError("The requested time is outside clinic hours.")

        with self.SessionLocal() as booking_session:
            try:
                with booking_session.begin():
                    patient = booking_session.scalar(
                        select(Patient).where(Patient.phone == phone_number)
                    )
                    if patient is None:
                        patient = Patient(name=patient_name, phone=phone_number)
                        booking_session.add(patient)
                        booking_session.flush()
                    elif patient.name != patient_name:
                        patient.name = patient_name

                    appointment = Appointment(
                        patient_id=patient.id,
                        patient_name=patient_name,
                        phone_number=phone_number,
                        visit_type=self._enum_value(visit_type),
                        preferred_date_time=scheduled_at,
                        source_channel=source_channel,
                        notes=notes,
                        status=status,
                    )
                    booking_session.add(appointment)
                    booking_session.flush()
                    self._queue_appointment_messages(booking_session, appointment)
            except IntegrityError as error:
                raise SlotUnavailableError(
                    "The requested appointment time is no longer available."
                ) from error

            booking_session.refresh(appointment)
            booking_session.expunge(appointment)
            return appointment

    @staticmethod
    def _message_body(appointment: Appointment, message_type: OutboxMessageType) -> str:
        appointment_time = appointment.preferred_date_time.strftime("%Y-%m-%d %H:%M")
        if message_type == OutboxMessageType.confirmation:
            return (
                f"Your appointment is booked for {appointment_time}. "
                "Please confirm, cancel, or request a new time."
            )
        return f"Reminder: your clinic appointment is at {appointment_time}."

    def _queue_appointment_messages(
        self, session: Session, appointment: Appointment
    ) -> None:
        """Create the confirmation and future reminder messages in one transaction."""
        now = self._clinic_now()
        schedule = [(OutboxMessageType.confirmation, now)]
        for message_type, offset in (
            (OutboxMessageType.reminder_24h, timedelta(hours=24)),
            (OutboxMessageType.reminder_4h, timedelta(hours=4)),
        ):
            scheduled_for = appointment.preferred_date_time - offset
            if scheduled_for > now:
                schedule.append((message_type, scheduled_for))

        for message_type, scheduled_for in schedule:
            session.add(
                MessageOutbox(
                    appointment_id=appointment.id,
                    message_type=message_type,
                    body=self._message_body(appointment, message_type),
                    scheduled_for=scheduled_for,
                    status=OutboxMessageStatus.queued,
                )
            )

    @staticmethod
    def _cancel_queued_messages(session: Session, appointment_id: int) -> None:
        session.execute(
            update(MessageOutbox)
            .where(
                MessageOutbox.appointment_id == appointment_id,
                MessageOutbox.status == OutboxMessageStatus.queued,
            )
            .values(status=OutboxMessageStatus.cancelled)
        )

    def is_slot_available(self, preferred_date_time: str | datetime) -> bool:
        """Return whether one exact business-hours slot is not actively booked."""
        try:
            scheduled_at = self._parse_datetime(preferred_date_time)
        except ValueError:
            return False

        if not self._is_clinic_slot(scheduled_at):
            return False

        active_statuses = (
            AppointmentStatus.pending,
            AppointmentStatus.confirmed,
            AppointmentStatus.rescheduled,
        )
        with self.SessionLocal() as availability_session:
            appointment_id = availability_session.scalar(
                select(Appointment.id)
                .where(
                    Appointment.preferred_date_time == scheduled_at,
                    Appointment.status.in_(active_statuses),
                )
                .limit(1)
            )
        return appointment_id is None

    def get_available_slots(self, day: str) -> List[str]:
        """Return the free hourly slots for one date from persisted appointments."""
        requested_day = self._parse_day(day)

        day_start = datetime.combine(requested_day, time(hour=9))
        day_end = datetime.combine(requested_day, time(hour=17))
        active_statuses = (
            AppointmentStatus.pending,
            AppointmentStatus.confirmed,
            AppointmentStatus.rescheduled,
        )
        with self.SessionLocal() as availability_session:
            booked_slots = set(
                availability_session.scalars(
                    select(Appointment.preferred_date_time).where(
                        Appointment.preferred_date_time >= day_start,
                        Appointment.preferred_date_time < day_end,
                        Appointment.status.in_(active_statuses),
                    )
                ).all()
            )

        now_in_clinic = self._clinic_now()
        return [
            f"{hour:02d}:00 - {hour + 1:02d}:00"
            for hour in range(9, 17)
            if (
                datetime.combine(requested_day, time(hour=hour)) > now_in_clinic
                and datetime.combine(requested_day, time(hour=hour)) not in booked_slots
            )
        ]

    @staticmethod
    def _enum_value(value):
        return value.value if hasattr(value, "value") else value

    @staticmethod
    def _validate_patient_name(value: str) -> str:
        if not isinstance(value, str) or len(value.strip()) < 2:
            raise InvalidBookingDetailsError("Please provide the patient's full name.")
        return value.strip()

    @staticmethod
    def _validate_visit_type(value: str | VisitType) -> str:
        normalized = ClinicDatabase._enum_value(value)
        if not isinstance(normalized, str) or not normalized.strip():
            raise InvalidBookingDetailsError("Please provide the visit type.")
        return normalized.strip()

    @staticmethod
    def _normalize_phone_number(value: str) -> str:
        if not isinstance(value, str):
            raise InvalidBookingDetailsError("Please provide a valid Egyptian phone number.")

        normalized = value.translate(ARABIC_DIGIT_TRANSLATION)
        normalized = re.sub(r"[\s()-]", "", normalized)
        if not EGYPTIAN_PHONE_PATTERN.fullmatch(normalized):
            raise InvalidBookingDetailsError(
                "Please provide a valid Egyptian mobile number, e.g. 01012345678."
            )
        if normalized.startswith("0"):
            return f"+20{normalized[1:]}"
        if normalized.startswith("0020"):
            return f"+{normalized[2:]}"
        return normalized

    @staticmethod
    def _parse_day(value: str | date) -> date:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if not isinstance(value, str):
            raise InvalidBookingDetailsError("Please provide an ISO-8601 appointment date.")
        try:
            return date.fromisoformat(value)
        except ValueError as error:
            raise InvalidBookingDetailsError(
                "Please provide the appointment date in YYYY-MM-DD format."
            ) from error

    @staticmethod
    def _parse_datetime(value: str | datetime) -> datetime:
        if isinstance(value, datetime):
            parsed = value
        elif not isinstance(value, str):
            raise InvalidBookingDetailsError(
                "Please provide the appointment date and time in ISO-8601 format."
            )
        else:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError as error:
                raise InvalidBookingDetailsError(
                    "Please provide the appointment date and time in ISO-8601 format."
                ) from error

        if parsed.tzinfo is not None:
            return parsed.astimezone(CLINIC_TIMEZONE).replace(tzinfo=None)
        return parsed

    @staticmethod
    def _clinic_now() -> datetime:
        return datetime.now(CLINIC_TIMEZONE).replace(tzinfo=None)

    @classmethod
    def _is_clinic_slot(cls, value: datetime) -> bool:
        now_in_clinic = cls._clinic_now()
        return (
            value > now_in_clinic
            and value.minute == 0
            and value.second == 0
            and 9 <= value.hour < 17
        )

    def get_appointment(self, appointment_id: int) -> Optional[Appointment]:
        return self.session.get(Appointment, appointment_id)

    def list_appointments(
        self,
        patient_id: Optional[int] = None,
        status: Optional[AppointmentStatus] = None,
    ) -> List[Appointment]:
        query = self.session.query(Appointment)
        if patient_id is not None:
            query = query.filter(Appointment.patient_id == patient_id)
        if status is not None:
            query = query.filter(Appointment.status == status)
        return query.order_by(Appointment.preferred_date_time).all()
    def list_appointments_by_day(self) -> List[Appointment]:
        return (
            self.session.query(Appointment)
            .order_by(Appointment.preferred_date_time)
            .all()
        )
    def update_appointment_status(
        self, appointment_id: int, status: AppointmentStatus
    ) -> Optional[Appointment]:
        with self.SessionLocal() as status_session:
            with status_session.begin():
                appointment = status_session.get(Appointment, appointment_id)
                if not appointment:
                    return None

                allowed_transitions = {
                    AppointmentStatus.pending: {
                        AppointmentStatus.confirmed,
                        AppointmentStatus.cancelled,
                        AppointmentStatus.rescheduled,
                        AppointmentStatus.no_show,
                    },
                    AppointmentStatus.confirmed: {
                        AppointmentStatus.cancelled,
                        AppointmentStatus.rescheduled,
                        AppointmentStatus.completed,
                        AppointmentStatus.no_show,
                    },
                    AppointmentStatus.rescheduled: {
                        AppointmentStatus.confirmed,
                        AppointmentStatus.cancelled,
                        AppointmentStatus.no_show,
                    },
                }
                if (
                    appointment.status != status
                    and status not in allowed_transitions.get(appointment.status, set())
                ):
                    raise InvalidAppointmentTransitionError(
                        f"Cannot change a {appointment.status.value} appointment "
                        f"to {status.value}."
                    )

                appointment.status = status
                appointment.updated_at = datetime.utcnow()
                if status == AppointmentStatus.cancelled:
                    self._cancel_queued_messages(status_session, appointment.id)
                elif status == AppointmentStatus.confirmed:
                    status_session.execute(
                        update(MessageOutbox)
                        .where(
                            MessageOutbox.appointment_id == appointment.id,
                            MessageOutbox.message_type == OutboxMessageType.confirmation,
                            MessageOutbox.status == OutboxMessageStatus.queued,
                        )
                        .values(status=OutboxMessageStatus.cancelled)
                    )
                elif status == AppointmentStatus.no_show:
                    patient = status_session.get(Patient, appointment.patient_id)
                    if patient:
                        patient.no_show_count += 1
                        if patient.no_show_count >= 2:
                            patient.risk_flag = True

            status_session.refresh(appointment)
            status_session.expunge(appointment)
            return appointment

    def confirm_appointment(self, appointment_id: int) -> Optional[Appointment]:
        return self.update_appointment_status(appointment_id, AppointmentStatus.confirmed)

    def cancel_appointment(self, appointment_id: int) -> Optional[Appointment]:
        return self.update_appointment_status(appointment_id, AppointmentStatus.cancelled)

    def reschedule_appointment(
        self, appointment_id: int, new_scheduled_at: datetime
    ) -> Optional[Appointment]:
        scheduled_at = self._parse_datetime(new_scheduled_at)
        if not self._is_clinic_slot(scheduled_at):
            raise SlotUnavailableError("The requested time is outside clinic hours.")

        with self.SessionLocal() as reschedule_session:
            try:
                with reschedule_session.begin():
                    appointment = reschedule_session.get(Appointment, appointment_id)
                    if not appointment:
                        return None
                    if appointment.status not in {
                        AppointmentStatus.pending,
                        AppointmentStatus.confirmed,
                        AppointmentStatus.rescheduled,
                    }:
                        raise InvalidAppointmentTransitionError(
                            f"Cannot reschedule a {appointment.status.value} appointment."
                        )
                    self._cancel_queued_messages(reschedule_session, appointment.id)
                    appointment.preferred_date_time = scheduled_at
                    appointment.status = AppointmentStatus.rescheduled
                    appointment.updated_at = datetime.utcnow()
                    reschedule_session.flush()
                    self._queue_appointment_messages(reschedule_session, appointment)
            except IntegrityError as error:
                raise SlotUnavailableError(
                    "The requested appointment time is no longer available."
                ) from error

            reschedule_session.refresh(appointment)
            reschedule_session.expunge(appointment)
            return appointment

    def list_due_outbox_messages(
        self, now: Optional[datetime] = None, limit: int = 100
    ) -> List[MessageOutbox]:
        """Return delivery-ready messages without reminding unconfirmed patients."""
        due_at = now or self._clinic_now()
        with self.SessionLocal() as outbox_session:
            messages = outbox_session.scalars(
                select(MessageOutbox)
                .join(Appointment)
                .where(
                    MessageOutbox.status == OutboxMessageStatus.queued,
                    MessageOutbox.scheduled_for <= due_at,
                    or_(
                        and_(
                            MessageOutbox.message_type
                            == OutboxMessageType.confirmation,
                            Appointment.status.in_(
                                (
                                    AppointmentStatus.pending,
                                    AppointmentStatus.rescheduled,
                                )
                            ),
                        ),
                        and_(
                            MessageOutbox.message_type.in_(
                                (
                                    OutboxMessageType.reminder_24h,
                                    OutboxMessageType.reminder_4h,
                                )
                            ),
                            Appointment.status == AppointmentStatus.confirmed,
                        ),
                    ),
                )
                .order_by(MessageOutbox.scheduled_for)
                .limit(limit)
            ).all()
            for message in messages:
                outbox_session.expunge(message)
            return messages

    def mark_outbox_message_sent(self, message_id: int) -> Optional[MessageOutbox]:
        """Mark a successfully delivered outbound message as sent."""
        with self.SessionLocal() as outbox_session:
            with outbox_session.begin():
                message = outbox_session.get(MessageOutbox, message_id)
                if not message or message.status != OutboxMessageStatus.queued:
                    return None
                message.status = OutboxMessageStatus.sent
                message.sent_at = datetime.utcnow()

            outbox_session.refresh(message)
            outbox_session.expunge(message)
            return message

    def delete_appointment(self, appointment_id: int) -> bool:
        appointment = self.get_appointment(appointment_id)
        if not appointment:
            return False
        self.session.delete(appointment)
        self.session.commit()
        return True

    # ---------------- Reminders ----------------

    def create_reminder(
        self,
        appointment_id: int,
        reminder_type: ReminderType,
        patient_response: Optional[PatientResponse] = None,
    ) -> Reminder:
        reminder = Reminder(
            appointment_id=appointment_id,
            reminder_type=reminder_type,
            patient_response=patient_response,
        )
        self.session.add(reminder)
        self.session.commit()
        self.session.refresh(reminder)
        return reminder

    def get_reminder(self, reminder_id: int) -> Optional[Reminder]:
        return self.session.get(Reminder, reminder_id)

    def list_reminders(self, appointment_id: int) -> List[Reminder]:
        return (
            self.session.query(Reminder)
            .filter(Reminder.appointment_id == appointment_id)
            .order_by(Reminder.sent_at)
            .all()
        )

    def set_reminder_response(
        self, reminder_id: int, patient_response: PatientResponse
    ) -> Optional[Reminder]:
        reminder = self.get_reminder(reminder_id)
        if not reminder:
            return None
        reminder.patient_response = patient_response
        self.session.commit()
        self.session.refresh(reminder)

        # keep appointment status in sync with the latest reminder response
        response_to_status = {
            PatientResponse.confirmed: AppointmentStatus.confirmed,
            PatientResponse.cancel: AppointmentStatus.cancelled,
            PatientResponse.reschedule: AppointmentStatus.rescheduled,
        }
        if patient_response in response_to_status:
            self.update_appointment_status(
                reminder.appointment_id, response_to_status[patient_response]
            )

        return reminder

    def delete_reminder(self, reminder_id: int) -> bool:
        reminder = self.get_reminder(reminder_id)
        if not reminder:
            return False
        self.session.delete(reminder)
        self.session.commit()
        return True
db_manager = ClinicDatabase()
# db_manager.create_patient(name="John Doe", phone="1234567890", category=PatientCategory.new)
# db_manager.create_appointment(
#     patient_id=1,
#     visit_type=VisitType.first_visit,
#     scheduled_at=datetime(2024, 7, 1, 10, 0),
#     source_channel=SourceChannel.whatsapp,
#     notes="Initial consultation",
# )
