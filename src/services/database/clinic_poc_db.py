from datetime import date, datetime, time
from typing import List, Optional

from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker, Session

from src.schema.clinic_poc_models import (
    Base,
    Patient,
    Appointment,
    Reminder,
    PatientCategory,
    VisitType,
    AppointmentStatus,
    SourceChannel,
    ReminderType,
    PatientResponse,
)


class SlotUnavailableError(ValueError):
    """Raised when an appointment slot is outside clinic hours or already booked."""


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
            except IntegrityError as error:
                raise SlotUnavailableError(
                    "The requested appointment time is no longer available."
                ) from error

            booking_session.refresh(appointment)
            booking_session.expunge(appointment)
            return appointment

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
        try:
            requested_day = date.fromisoformat(day)
        except (TypeError, ValueError):
            return []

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

        return [
            f"{hour:02d}:00 - {hour + 1:02d}:00"
            for hour in range(9, 17)
            if datetime.combine(requested_day, time(hour=hour)) not in booked_slots
        ]

    @staticmethod
    def _enum_value(value):
        return value.value if hasattr(value, "value") else value

    @staticmethod
    def _parse_datetime(value: str | datetime) -> datetime:
        if isinstance(value, datetime):
            return value
        if not isinstance(value, str):
            raise ValueError("preferred_date_time must be an ISO-8601 date-time string.")

        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(
                "preferred_date_time must use ISO-8601 format, e.g. 2026-07-20T10:00."
            ) from error

    @staticmethod
    def _is_clinic_slot(value: datetime) -> bool:
        return value.minute == 0 and value.second == 0 and 9 <= value.hour < 17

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
        appointment = self.get_appointment(appointment_id)
        if not appointment:
            return None
        appointment.status = status
        appointment.updated_at = datetime.utcnow()
        self.session.commit()
        self.session.refresh(appointment)

        if status == AppointmentStatus.no_show:
            self.increment_no_show(appointment.patient_id)

        return appointment

    def reschedule_appointment(
        self, appointment_id: int, new_scheduled_at: datetime
    ) -> Optional[Appointment]:
        appointment = self.get_appointment(appointment_id)
        if not appointment:
            return None
        appointment.preferred_date_time = self._parse_datetime(new_scheduled_at)
        appointment.status = AppointmentStatus.rescheduled
        appointment.updated_at = datetime.utcnow()
        self.session.commit()
        self.session.refresh(appointment)
        return appointment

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
