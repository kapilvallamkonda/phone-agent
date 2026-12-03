"""Published plans and prices, in one place: the public /pricing page (and its calculator)
and the fees sections of the terms (legal.py) read them from here.

Open pricing: every plan has every feature, prices and extra-minute rates are public all
the way up (no "contact sales"), monthly, no setup fee, cancel anytime. Minutes are counted
per call from when it connects to when it ends, rounded up to the whole minute (as Twilio
bills us). New businesses get TRIAL_DAYS free with TRIAL_MINUTES a month and no card; when
the trial ends the line pauses until they choose a plan, nothing is charged automatically.

Billing itself (subscriptions, metering, trial reminders, the pause) isn't built yet:
docs/DESIGN.md 16f.
"""

from __future__ import annotations

import html
import json
import math
from dataclasses import asdict, dataclass

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

TRIAL_DAYS = 90
TRIAL_MINUTES = 500  # a month, during the trial


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    price: int  # dollars a month
    minutes: int  # included a month
    extra: float  # dollars per extra minute
    blurb: str


PLANS = [
    Plan("growth", "Growth", 149, 500, 0.42, "For a steady line: a few calls an hour."),
    Plan("busy", "Busy", 399, 1000, 0.40, "For a busy lunch and dinner rush."),
    Plan("rush", "Rush", 1999, 5000, 0.36, "For the phone that never stops: 60 to 100+ calls a day."),
]

FEATURES = [
    "Answers every call, day and night, many at once",
    "Takes orders and answers questions from your menu",
    "English, Telugu, Hindi, Tamil and Kannada",
    "Payment links by text",
    "Square and Clover point-of-sale connections (Toast coming soon)",
    "Call transcripts, orders and insights in your dashboard",
    "Unlimited team members",
]


def monthly_cost(plan: Plan, minutes: int) -> float:
    return plan.price + max(0, minutes - plan.minutes) * plan.extra


def billed_minutes(calls_per_day: float, minutes_per_call: float, days: int = 30) -> int:
    """Each call is rounded up to the whole minute."""
    return int(round(calls_per_day * days)) * max(1, math.ceil(minutes_per_call - 1e-9))


def recommend(minutes: int) -> Plan:
    """The cheapest plan for a month's minutes."""
    return min(PLANS, key=lambda p: (monthly_cost(p, minutes), p.price))


def _money(v: float) -> str:
    return f"${v:,.0f}" if v == int(v) else f"${v:,.2f}"


def fees_text() -> str:
    """For the terms (legal.py)."""
    plans = "; ".join(f"{p.name} {_money(p.price)} a month with {p.minutes:,} minutes, then "
                      f"{_money(p.extra)} a minute" for p in PLANS)
    return (f"The first {TRIAL_DAYS} days are free, with {TRIAL_MINUTES} minutes a month and no card "
            f"needed. When the trial ends, your line pauses until you choose a plan; nothing is "
            f"charged automatically. Plans ({plans}) are billed monthly in advance, and extra minutes "
            f"at the end of the month. Minutes are counted per call from when it connects to when "
            f"it ends, rounded up to the whole minute. Unused minutes don't carry over. Prices are "
            f"published at /pricing.")


def _cards() -> str:
    out = []
    for p in PLANS:
        out.append(
            f"<article class='plan' id='plan-{p.id}'><h3>{html.escape(p.name)}</h3>"
            f"<p class='price'><span class='amt'>{_money(p.price)}</span><span class='per'>/month</span></p>"
            f"<p class='blurb'>{html.escape(p.blurb)}</p><ul class='facts'>"
            f"<li><b>{p.minutes:,}</b> minutes included</li>"
            f"<li>About <b>{p.minutes // 75:,}–{p.minutes // 45:,}</b> calls a day</li>"
            f"<li>Extra minutes <b>{_money(p.extra)}</b></li>"
            f"<li><b>{_money(round(p.price / p.minutes, 2))}</b> a minute, effectively</li></ul></article>")
    return "".join(out)


def page() -> str:
    from . import brand

    data = {"plans": [asdict(p) for p in PLANS], "trial_days": TRIAL_DAYS, "trial_minutes": TRIAL_MINUTES}
    text = brand.page("pricing.html", TRIAL_DAYS=TRIAL_DAYS, TRIAL_MINUTES=TRIAL_MINUTES)
    features = "".join(f"<li>{html.escape(f)}</li>" for f in FEATURES)
    return (text.replace("<!--PLANS-->", _cards()).replace("<!--FEATURES-->", features)
            .replace("<!--DATA-->", json.dumps(data).replace("<", "\\u003c")))


@router.get("/pricing", response_class=HTMLResponse)
async def pricing_page() -> HTMLResponse:
    from .manage import page_headers

    return HTMLResponse(page(), headers=page_headers())
