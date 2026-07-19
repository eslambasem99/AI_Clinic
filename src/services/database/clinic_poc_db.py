from datetime import datetime
from typing import List, Optional

from sqlalchemy import create_engine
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


class ClinicDatabase:
    def __init__(self, database_url: str = "sqlite:///clinic_poc.db", echo: bool = False):
        self.engine = create_engine(database_url, echo=echo)
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)
        self.session: Session = self.SessionLocal()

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
        patient_id: int,
        visit_type: VisitType,
        scheduled_at: datetime,
        source_channel: SourceChannel,
        notes: Optional[str] = None,
        status: AppointmentStatus = AppointmentStatus.pending,
    ) -> Appointment:
        appointment = Appointment(
            patient_id=patient_id,
            visit_type=visit_type,
            scheduled_at=scheduled_at,
            source_channel=source_channel,
            notes=notes,
            status=status,
        )
        self.session.add(appointment)
        self.session.commit()
        self.session.refresh(appointment)
        return appointment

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
        return query.order_by(Appointment.scheduled_at).all()
    def list_appointments_by_day(self) -> List[Appointment]:
        return (
            self.session.query(Appointment)
            .order_by(Appointment.scheduled_at)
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
        appointment.scheduled_at = new_scheduled_at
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