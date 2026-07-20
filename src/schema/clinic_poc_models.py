"""SQLAlchemy models for the AI Clinic application."""

import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


class PatientCategory(str, enum.Enum):
    new = "new"
    returning = "returning"


class VisitType(str, enum.Enum):
    first_visit = "first_visit"
    follow_up = "follow_up"
    pregnancy = "pregnancy"
    post_procedure = "post_procedure"
    consultation = "consultation"
    other = "other"


class AppointmentStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    cancelled = "cancelled"
    rescheduled = "rescheduled"
    completed = "completed"
    no_show = "no_show"


class SourceChannel(str, enum.Enum):
    ai_clinic = "ai_clinic"
    phone = "phone"
    whatsapp = "whatsapp"
    walk_in = "walk_in"


class ReminderType(str, enum.Enum):
    sms = "sms"
    whatsapp = "whatsapp"
    phone = "phone"


class PatientResponse(str, enum.Enum):
    confirmed = "confirmed"
    cancel = "cancel"
    reschedule = "reschedule"


class OutboxMessageType(str, enum.Enum):
    confirmation = "confirmation"
    reminder_24h = "reminder_24h"
    reminder_4h = "reminder_4h"


class OutboxMessageStatus(str, enum.Enum):
    queued = "queued"
    sent = "sent"
    cancelled = "cancelled"


class Patient(Base):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True)
    name = Column(String(150), nullable=False)
    phone = Column(String(30), nullable=False, unique=True, index=True)
    category = Column(Enum(PatientCategory), nullable=False, default=PatientCategory.new)
    no_show_count = Column(Integer, nullable=False, default=0)
    risk_flag = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    appointments = relationship(
        "Appointment", back_populates="patient", cascade="all, delete-orphan"
    )


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        # Cancelled appointments release their time; active ones must remain unique.
        Index(
            "uq_active_appointment_slot",
            "preferred_date_time",
            unique=True,
            sqlite_where=text(
                "status IN ('pending', 'confirmed', 'rescheduled')"
            ),
        ),
    )

    id = Column(Integer, primary_key=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False, index=True)

    # These values exactly mirror the book_appointment tool arguments.
    patient_name = Column(String(150), nullable=False, index=True)
    phone_number = Column(String(30), nullable=False, index=True)
    visit_type = Column(String(100), nullable=False)
    preferred_date_time = Column(DateTime, nullable=False, index=True)

    status = Column(
        Enum(AppointmentStatus), nullable=False, default=AppointmentStatus.pending
    )
    source_channel = Column(
        Enum(SourceChannel), nullable=False, default=SourceChannel.ai_clinic
    )
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    patient = relationship("Patient", back_populates="appointments")
    reminders = relationship(
        "Reminder", back_populates="appointment", cascade="all, delete-orphan"
    )
    outbox_messages = relationship(
        "MessageOutbox", back_populates="appointment", cascade="all, delete-orphan"
    )

    # Preserves compatibility with the existing dashboard and scheduling methods.
    @property
    def scheduled_at(self):
        return self.preferred_date_time

    @scheduled_at.setter
    def scheduled_at(self, value):
        self.preferred_date_time = value


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True)
    appointment_id = Column(
        Integer, ForeignKey("appointments.id"), nullable=False, index=True
    )
    reminder_type = Column(Enum(ReminderType), nullable=False)
    sent_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    patient_response = Column(Enum(PatientResponse), nullable=True)

    appointment = relationship("Appointment", back_populates="reminders")


class MessageOutbox(Base):
    """A queued clinic message, ready for a later WhatsApp/SMS integration."""

    __tablename__ = "message_outbox"

    id = Column(Integer, primary_key=True)
    appointment_id = Column(
        Integer, ForeignKey("appointments.id"), nullable=False, index=True
    )
    message_type = Column(Enum(OutboxMessageType), nullable=False)
    body = Column(Text, nullable=False)
    scheduled_for = Column(DateTime, nullable=False, index=True)
    status = Column(
        Enum(OutboxMessageStatus),
        nullable=False,
        default=OutboxMessageStatus.queued,
        index=True,
    )
    sent_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    appointment = relationship("Appointment", back_populates="outbox_messages")
