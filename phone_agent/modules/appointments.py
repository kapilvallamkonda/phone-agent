"""The appointments module: appointment *requests* staff confirm.

The agent can't see the business's calendar, so it never books: it collects the service,
the times that suit the caller (with a backup), their name and number, and records a
request. Staff see it in /manage (Requests) with "Confirm" and "Offer another time"; each
texts the caller (if they agreed to a text) from the shared TWILIO_SMS_FROM number, or staff
call them. The staff number (settings.notify_phone) gets a text for each new request.

Stored with custom requests (Store.save_inquiry, kind "appointment"), numbered per business.
Live availability and booking on the call is the bookings module (coming soon).
"""

from __future__ import annotations

from ..order import OrderError, normalize_phone
from ..session import BadInput, CallSession, ToolError, opt, req, tool
from .inquiries import _notify_staff

TOOLS: list[dict] = [
    tool(
        "request_appointment",
        "Record an appointment request for the team to confirm. Only after reading it back (service, "
        "the times that suit them, name) and hearing the caller confirm it.",
        {
            "service": {"type": "string", "description": "What the appointment is for, using the service's "
                        "name from the list when there is one, e.g. 'Bridal henna (both hands)'."},
            "preferred_times": {"type": "string", "description": "The times that suit them, with real dates and "
                                "day names, most preferred first, e.g. 'Tue Dec 9 after 4 pm, or Wed Dec 10 "
                                "morning'."},
            "notes": {"type": "string", "description": "Anything else that matters: who it's for, number of "
                      "people, a staff member they prefer, questions for the team."},
            "name": {"type": "string", "description": "The caller's name."},
            "phone": {"type": "string", "description": "Number to reach them on, if not the one they're "
                      "calling from."},
            "ok_to_text": {"type": "boolean", "description": "True if the caller agreed to get the confirmation "
                           "by text message."},
            "caller_confirmed": {"type": "boolean", "description": "True only if the caller confirmed the "
                                 "read-back request."},
        },
        ["service", "preferred_times", "name", "ok_to_text", "caller_confirmed"],
    ),
]


def start(session: CallSession) -> None:
    session.appointment_number = None


def handle(session: CallSession, name: str, args: dict) -> dict:
    if name != "request_appointment":
        raise KeyError(name)
    if req(args, "caller_confirmed", bool) is not True:
        raise ToolError("Read the request back to the caller and get their confirmation first.")
    service = " ".join(req(args, "service", str).split())[:200]
    times = " ".join(req(args, "preferred_times", str).split())[:300]
    customer = " ".join(req(args, "name", str).split())[:80]
    if not service:
        raise BadInput("service is empty")
    if not times:
        raise ToolError("Ask which days and times suit them, and a backup.")
    if not customer:
        raise ToolError("Ask the caller's name for the request.")
    try:
        phone = normalize_phone(opt(args, "phone", str, "").strip() or session.caller_phone or "")
    except OrderError:
        raise ToolError("Ask for a phone number the team can reach them on.")
    record = {
        "summary": f"Appointment: {service}",
        "details": opt(args, "notes", str, "").strip()[:2000],
        "customer_name": customer,
        "customer_phone": phone,
        "kind": "appointment",
        "preferred_times": times,
        "ok_to_text": req(args, "ok_to_text", bool),
    }
    catalog = session.catalog
    number = None
    if session.store is not None and catalog.business_id is not None:
        number = session.store.save_inquiry(catalog.business_id, call_id=session.call_id, **record)
        session.store.track("appointment_requested", catalog.business_id, call_id=session.call_id,
                            ok_to_text=record["ok_to_text"])
        _notify_staff(session, number, {**record, "event_date": None,
                                        "summary": f"{record['summary']} ({times})"})
    session.appointment_number = number
    how = "text" if record["ok_to_text"] else "call"
    return {"recorded": True, "request_number": number,
            "tell_caller": f"The team will {how} them to confirm a time. It isn't booked until they do."}


_SECTION = """\
Appointment requests:
- You can't see the calendar or book, but you can take a request for the team to confirm. Ask \
which service it's for, which days and times suit them (and a backup), and their name; the number \
they're calling from is used unless they give another. Ask if it's OK to text them the \
confirmation.
- Turn "tomorrow" or "next Tuesday" into real dates, and say them back with the day name.
- Read the request back, and once they confirm, call request_appointment. Tell them the team \
will confirm a time, and that it isn't booked until then."""


def prompt(catalog, payment_links: bool) -> str:
    return _SECTION
