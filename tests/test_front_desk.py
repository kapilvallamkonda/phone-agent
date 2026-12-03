"""The front desk template (services, questions, messages) and appointment requests
(modules/appointments.py), plus the "tell us about your business" suggestion."""

import json
from pathlib import Path

from phone_agent.businesses import BusinessDirectory
from phone_agent.catalog import parse_catalog
from phone_agent.catalog_check import check_catalog
from phone_agent.prompts import build_system_prompt
from phone_agent.settings_schema import settings_for
from phone_agent.storage import Store
from phone_agent.templates import get_template
from phone_agent.tools import CallSession, run_tool, start_session, tools_for

from .conftest import seed_business
from .fakes import message, text_block
from .test_consultative import FakeSms

STARTER = json.loads((Path(__file__).resolve().parent.parent / "data" / "templates" / "front_desk.json").read_text())


def front_desk(**settings):
    return parse_catalog({**STARTER, "settings": {**STARTER["settings"], **settings}})


def appt_args(**over):
    args = {"service": "Bridal henna", "preferred_times": "Sat Dec 13 morning, or Sun Dec 14 after 2 pm",
            "name": "Priya", "ok_to_text": True, "caller_confirmed": True, "notes": "For a wedding on the 20th"}
    return {**args, **over}


def test_front_desk_lists_services_without_orders():
    catalog = front_desk()
    names = {t["name"] for t in tools_for(catalog.template.modules)}
    assert {"request_appointment", "record_inquiry", "end_call"} <= names
    assert not names & {"add_item", "place_order", "set_pickup_time"}
    prompt = build_system_prompt(catalog)
    assert "bridal_henna | Bridal henna | price on request" in prompt
    assert "henna_hands | Henna, both hands | $40.00" in prompt
    assert "Typical pickup time" not in prompt and "Order types" not in prompt
    assert "call request_appointment" in prompt and "never promise a time" in prompt
    result = check_catalog(STARTER)
    assert result["errors"] == [] and not any("tax" in b.lower() or "payment" in b.lower() for b in result["blockers"])
    paths = {f["path"] for f in settings_for(get_template("front_desk"))}
    assert "tax_rate" not in paths and "pickup_minutes" not in paths and "about" in paths


def test_a_front_desk_can_start_with_no_services_but_a_shop_cant():
    empty = {**STARTER, "items": []}
    assert check_catalog(empty)["errors"] == []
    assert "(none listed" in build_system_prompt(parse_catalog(empty))
    shop = {**empty, "template": "retail"}
    assert check_catalog(shop)["errors"]
    priceless = {**STARTER, "template": "retail", "items": [{**STARTER["items"][3]}]}
    assert any("price" in e for e in check_catalog(priceless)["errors"])


def test_request_appointment_saves_it_and_texts_staff():
    store = Store(":memory:")
    raw = {**STARTER, "settings": {**STARTER["settings"], "notify_phone": "(512) 555-0123"}}
    bid = seed_business(store, "threading", "+15550001234", raw)
    sms = FakeSms()
    session = start_session(CallSession(catalog=BusinessDirectory(store).get(bid), store=store, call_id="CA1",
                                        caller_phone="+15125550199", sms=sms))
    text, err = run_tool(session, "request_appointment", appt_args(caller_confirmed=False))
    assert err and "confirmation" in text
    text, err = run_tool(session, "request_appointment", appt_args(preferred_times=" "))
    assert err and "times" in text
    text, err = run_tool(session, "request_appointment", appt_args())
    out = json.loads(text)
    assert not err and out["request_number"] == 1 and "isn't booked" in out["tell_caller"]
    [q] = store.inquiries(bid)
    assert (q["kind"], q["summary"], q["ok_to_text"], q["customer_phone"]) == (
        "appointment", "Appointment: Bridal henna", True, "+15125550199")
    assert q["preferred_times"].startswith("Sat Dec 13")
    assert sms.done.wait(2)
    to, body = sms.sent[0]
    assert to == "+15125550123" and "Bridal henna" in body and "Sat Dec 13" in body
    text, _ = run_tool(session, "request_appointment", appt_args(ok_to_text=False))
    assert "call them" in json.loads(text)["tell_caller"]


def test_staff_confirm_or_offer_a_time_and_the_caller_is_texted(tmp_path, monkeypatch):
    from phone_agent import server

    from .test_onboarding import W, new_business, sign_in
    from .test_onboarding import app as onboarding_app

    gen = onboarding_app.__wrapped__(tmp_path, monkeypatch)
    c, store, _, _ = next(gen)
    try:
        sms = FakeSms()
        server.app.state.sms = sms
        sign_in(c, store)
        bid = new_business(c, "Threading Studio", template="front_desk")["id"]
        store.save_inquiry(bid, call_id="CA1", summary="Appointment: Bridal henna", customer_name="Priya",
                           customer_phone="+15125550199", kind="appointment", preferred_times="Sat morning",
                           ok_to_text=True)
        store.save_inquiry(bid, call_id="CA2", summary="Appointment: Threading", customer_name="Ana",
                           customer_phone="+15125550100", kind="appointment", preferred_times="Mon", ok_to_text=False)
        store.save_inquiry(bid, call_id="CA3", summary="Quote for a party", customer_name="Raj")
        url = f"/api/manage/businesses/{bid}/inquiries"
        r = c.post(f"{url}/1/reply", json={"action": "confirm", "time": "Sat Dec 13, 10 am"}, headers=W).json()
        assert r["status"] == "confirmed" and r["texted"] is True
        to, body = sms.sent[-1]
        assert to == "+15125550199" and "confirmed for Sat Dec 13, 10 am" in body and "Reply STOP" in body
        assert store.inquiry(bid, 1)["confirmed_time"] == "Sat Dec 13, 10 am"
        r = c.post(f"{url}/2/reply", json={"action": "offer", "time": "Tue 3 pm"}, headers=W).json()
        assert r["status"] == "contacted" and r["texted"] is False and r["call_them"] is True  # didn't agree to texts
        assert len(sms.sent) == 1
        assert c.post(f"{url}/3/reply", json={"action": "confirm", "time": "x"}, headers=W).status_code == 404
        assert c.post(f"{url}/1/reply", json={"action": "book", "time": "x"}, headers=W).status_code == 400
        assert c.post(f"{url}/1/reply", json={"action": "confirm", "time": " "}, headers=W).status_code == 400
        assert [q["kind"] for q in c.get(url).json()] == ["request", "appointment", "appointment"]
    finally:
        server.app.state.__dict__.pop("sms", None)
        next(gen, None)


def test_describing_the_business_suggests_a_setup(tmp_path, monkeypatch):
    from .test_onboarding import W, sign_in
    from .test_onboarding import app as onboarding_app

    gen = onboarding_app.__wrapped__(tmp_path, monkeypatch)
    c, store, fake, _ = next(gen)
    try:
        sign_in(c, store)
        fake.script = [message(text_block(json.dumps({
            "template": "front_desk", "fit": "partial", "not_yet": ["booking straight into a calendar"],
            "about": "Family eyebrow threading and henna salon in Austin.",
            "explanation": "Your assistant will answer questions and take appointment requests."})))]
        r = c.post("/api/manage/suggest-template", json={"description": "We do threading and bridal henna, "
                                                                        "and want callers to book online."}, headers=W).json()
        assert r["template"] == "front_desk" and r["fit"] == "partial"
        assert r["not_yet"] == ["booking straight into a calendar"] and "threading" in r["about"]
        system = fake.requests[-1]["system"]
        kinds = system.split("Kinds of setup:")[1].split("The assistant")[0]
        assert "- front_desk:" in kinds and "- restaurant:" in kinds and "- salon:" not in kinds  # coming soon
        [event] = [e for e in store.read("SELECT kind, props FROM events") if e[0] == "business_described"]
        assert "calendar" in event[1]
        # The draft "about" is kept when the business is created.
        b = c.post("/api/manage/businesses", json={"name": "Threading Studio", "template": "front_desk",
                                                   "about": r["about"]}, headers=W).json()
        assert b["catalog"]["settings"]["about"].startswith("Family eyebrow")
        assert "tax_rate" not in b["catalog"]["settings"]
        # Too short, or the model failing: the owner just picks the type themselves.
        assert c.post("/api/manage/suggest-template", json={"description": "hi"}, headers=W).status_code == 400
        fake.script = [message(text_block("not json"))]
        assert c.post("/api/manage/suggest-template", json={"description": "a bakery with cakes"},
                      headers=W).json() == {"template": None}
    finally:
        next(gen, None)
