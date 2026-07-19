import enum
from datetime import datetime

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    DateTime,
    Boolean,
    ForeignKey,
    Enum,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


# ---------- Enums ----------

class PatientCategory(str, enum.Enum):
    new = "new"
    follow_up = "follow_up"
    pregnancy = "pregnancy"
    post_procedure = "post_procedure"


class VisitType(str, enum.Enum):
    first_visit = "first_visit"
    follow_up = "follow_up"
    pregnancy_follow_up = "pregnancy_follow_up"
    post_procedure = "post_procedure"


class AppointmentStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    cancelled = "cancelled"
    rescheduled = "rescheduled"
    completed = "completed"
    no_show = "no_show"


class SourceChannel(str, enum.Enum):
    whatsapp = "whatsapp"
    messenger = "messenger"
    website = "website"


class ReminderType(str, enum.Enum):
    confirmation = "confirmation"
    reminder_24h = "24h"
    reminder_4h = "4h"


class PatientResponse(str, enum.Enum):
    confirmed = "confirmed"
    cancel = "cancel"
    reschedule = "reschedule"
    no_response = "no_response"


# ---------- Tables ----------

class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    phone = Column(String(30), nullable=False, unique=True, index=True)
    category = Column(Enum(PatientCategory), nullable=False, default=PatientCategory.new)
    no_show_count = Column(Integer, nullable=False, default=0)
    risk_flag = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    appointments = relationship(
        "Appointment", back_populates="patient", cascade="all, delete-orphan"
    )


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)
    visit_type = Column(Enum(VisitType), nullable=False)
    scheduled_at = Column(DateTime, nullable=False)
    status = Column(Enum(AppointmentStatus), nullable=False, default=AppointmentStatus.pending)
    source_channel = Column(Enum(SourceChannel), nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    patient = relationship("Patient", back_populates="appointments")
    reminders = relationship(
        "Reminder", back_populates="appointment", cascade="all, delete-orphan"
    )


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=False, index=True)
    reminder_type = Column(Enum(ReminderType), nullable=False)
    sent_at = Column(DateTime, default=datetime.utcnow)
    patient_response = Column(Enum(PatientResponse), nullable=True)

    appointment = relationship("Appointment", back_populates="reminders")


