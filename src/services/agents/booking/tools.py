from src.services.database import db_manager
dummy_appointments = [
    {
        "id": 1,
        "patient_id": 1,
        "visit_type": "first_visit",
        "scheduled_at": "2026-07-19 10:00:00",
        "status": "pending",
    },
    {
        "id": 2,
        "patient_id": 2,
        "visit_type": "follow_up",
        "scheduled_at": "2026-07-19 11:00:00",
        "status": "pending",
    },
    {
        "id": 3,
        "patient_id": 3,
        "visit_type": "pregnancy",
        "scheduled_at": "2026-07-19 12:00:00",
        "status": "pending",
    },
    {
        "id": 4,
        "patient_id": 4,
        "visit_type": "post_procedure",
        "scheduled_at": "2026-07-19 13:00:00",
        "status": "pending",
    },
    {
        "id": 5,
        "patient_id": 5,
        "visit_type": "first_visit",
        "scheduled_at": "2026-07-19 14:00:00",
        "status": "pending",
    },

]

def check_available_slots(day):
    """Return the clinic's unbooked hourly slots for ``day``.

    A slot is unavailable only when an appointment in the list has the same
    date and start hour. All other hours in the 09:00--17:00 clinic schedule
    remain available.
    """
    booked_hours = {
        appointment["scheduled_at"].split()[1].split(":")[0]
        for appointment in dummy_appointments
        if appointment["scheduled_at"].split()[0] == day
    }

    return [
        f"{hour}:00 - {hour + 1}:00"
        for hour in range(9, 17)
        if str(hour) not in booked_hours
    ]


def book_appointment(patient_name, phone_number, visit_type, preferred_date_time, first_visit_or_follow_up, category, important_note):
    """Book an appointment for a patient."""
    db_manager.add_appointment(
        patient_name=patient_name,
        phone_number=phone_number,
        visit_type=visit_type,
        preferred_date_time=preferred_date_time,
        first_visit_or_follow_up=first_visit_or_follow_up,
        category=category,
        important_note=important_note,
    )
    return {
        "message": f"Appointment booked for {patient_name} on {preferred_date_time}.",
        "details": {
            "phone_number": phone_number,
            "visit_type": visit_type,
            "first_visit_or_follow_up": first_visit_or_follow_up,
            "category": category,
            "important_note": important_note,
        },
    }