"""Terms businesses accept, in two stages, and the public pages that show them.

  Stage 1, the account: Terms of Service (with the data processing, acceptable use and AI
  sections) and the Privacy Policy. Accepted with an unticked checkbox on the sign-in card
  (passed through Google sign-in) or, for an existing account or after the terms change,
  on a screen shown before anything else. Needed to create a business.
  Stage 2, the phone line: the go-live terms (catalog accuracy, AI notice to callers, not
  for emergencies, number ownership and porting, texts, permitted businesses, fees),
  accepted per business with its legal identity before a number is bought or requested.

Every acceptance is recorded (storage.py `acceptances`): who, which document and version,
when, IP and browser, and for stage 2 the business and the identity it gave. Changing a
version below asks everyone to accept again. The wording is a DRAFT pending legal review
(docs/DESIGN.md 16e); the banner on each page says so.

  GET /legal, /legal/terms, /legal/privacy, /legal/go-live   the documents (public)
"""

from __future__ import annotations

import html

from . import brand

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

TERMS_VERSION = "2026-12-02-draft"  # Terms of Service + Privacy Policy (stage 1)
GO_LIVE_VERSION = "2026-12-02-draft"  # go-live terms (stage 2)
DRAFT = True
CONTACT = "legal@ringcart.ai"

BUSINESS_TYPES = {"llc": "LLC", "corporation": "Corporation", "partnership": "Partnership",
                  "sole_proprietor": "Sole proprietor", "nonprofit": "Nonprofit"}

# The go-live terms in brief, shown next to the checkbox (the full text is /legal/go-live).
GO_LIVE_SUMMARY = [
    "Your menu or catalog, prices, hours, taxes, allergens and ingredients are accurate, and you "
    "keep them up to date. The AI repeats what you entered and can mishear or make mistakes, "
    "so check orders in your dashboard.",
    "Every call starts by telling callers they're talking to an AI assistant and that the call "
    "is transcribed. You won't tell callers they're talking to a person, and you'll add any "
    "other notice your state requires.",
    "The number is not for emergencies and can't reach 911. Keep another way for callers to "
    "reach your staff.",
    "{{BRAND}} holds the number and assigns it to you while you're a customer. When you leave, "
    "you can ask to move it to another provider within 30 days; after that it may be released.",
    "Texts to callers are about their order only (payment links, confirmations), never "
    "marketing. You authorize {{BRAND}} to register your business with phone carriers using "
    "the details below.",
    "Your business and products are allowed under our Acceptable Use Policy. You handle "
    "age-restricted items, sales tax, permits and refunds; you are the seller, not {{BRAND}}.",
    "Fees are as shown in your plan: a monthly price plus per-minute usage, renewing monthly "
    "until you cancel.",
]


def _p(text: str) -> str:
    return f"<p>{html.escape(text)}</p>"


def _section(title: str, *paras: str) -> str:
    return f"<h2>{html.escape(title)}</h2>" + "".join(_p(t) for t in paras)


def _list(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{html.escape(i)}</li>" for i in items) + "</ul>"


SUBPROCESSORS = [
    ("Anthropic", "AI model (Claude): conversations with callers, reading menus, call reviews"),
    ("Twilio", "phone numbers, calls, real-time speech recognition and voice, text messages; "
               "through Twilio: ElevenLabs (voice), Google Cloud and Deepgram (speech recognition)"),
    ("Fly.io", "hosting and the database"),
    ("Google", "sign-in"),
    ("Stripe", "payment links, when payments are on"),
    ("Square, Clover, Shopify", "only when you connect your point of sale or store"),
    ("PostHog", "product analytics on the {{BRAND}} website (text and inputs masked)"),
    ("Sentry", "error reports (no caller details)"),
]

TERMS = "".join([
    _section("1. Who this agreement is with",
             "These Terms of Service are an agreement between {{BRAND}} (\"we\") and the business "
             "you register (\"you\"). By ticking the box and continuing, you confirm you're at "
             "least 18 and authorized to accept these terms for that business. The service is "
             "for businesses in the United States serving customers in the United States."),
    _section("2. The service",
             "{{BRAND}} gives your business an AI phone assistant that answers calls, answers "
             "questions from the information you provide, takes orders and requests, and can "
             "send callers order-related texts. Some features are marked beta or pilot and may "
             "change. We may change or improve the service; we'll tell you before removing a "
             "feature you rely on."),
    _section("3. Your account and team",
             "You sign in with Google or an invitation. You're responsible for everyone you add "
             "to your team and for what they do in your account. Tell us at once if you think "
             "your account has been misused."),
    _section("4. Your information and your business",
             "You're responsible for the information you give the assistant: your menu or "
             "catalog, prices, hours, taxes, allergens and ingredients, answers to questions, and "
             "greeting. You're the seller of everything ordered through the service and are "
             "responsible for fulfilling orders, refunds, sales tax, permits, food safety and "
             "age-restricted items. {{BRAND}} is not a party to your sales."),
    _section("5. AI",
             "The assistant uses artificial intelligence. It can mishear callers, misunderstand "
             "them or make mistakes, including in languages other than English and in noisy "
             "calls. Review orders and requests in your dashboard and confirm with the customer "
             "when something looks wrong. Every call starts by telling the caller they're "
             "talking to an AI assistant and that the call is transcribed; you may not remove "
             "that notice or tell callers they're talking to a person. Neither we nor our AI "
             "providers train AI models on your data or your callers' conversations."),
    _section("6. Callers' information (data processing)",
             "For your callers' information (what they say on calls, names, phone numbers and "
             "orders), you decide why it's collected and we process it only to provide the "
             "service to you, on your instructions, as your service provider or processor. We "
             "don't sell or share it, use it for our own purposes, or combine it with other "
             "businesses' data, except de-identified statistics about how the service performs. "
             "We keep it confidential, protect it with reasonable security, require the same of "
             "our subprocessors, help you answer your customers' requests to see or delete their "
             "information, tell you without undue delay if it's breached, and delete it when "
             "you ask or after your account closes. We don't record call audio or identify "
             "people by their voice. Our subprocessors are:"),
    _list([f"{n}: {d}" for n, d in SUBPROCESSORS]),
    _p("We'll update this list before adding a subprocessor, and you may object."),
    _section("7. Acceptable use",
             "You may not use the service for anything illegal or for: weapons, drugs, cannabis "
             "or CBD, adult content, gambling, or medical, legal or financial advice; to deceive "
             "or impersonate anyone; to collect card numbers, government ID numbers or health "
             "information by phone; to make marketing calls or texts; or to break the policies "
             "of our providers (Twilio's Acceptable Use Policy, Anthropic's Usage Policy and "
             "Stripe's restricted businesses list), which apply to you too. We may suspend the "
             "service if you break these rules or a provider suspends us because of your use."),
    _section("8. Not for emergencies",
             "The service can't connect anyone to 911 or other emergency services and must not "
             "be presented as a way to reach help in an emergency."),
    _section("9. Fees",
             "Fees are as shown in your plan: a monthly price plus per-minute usage, measured "
             "from when a call connects to when it ends. Plans renew monthly until you cancel, "
             "which you can do at any time in your account; cancellation takes effect at the end "
             "of the month. We'll give you 30 days' notice of price changes. Free pilots are "
             "free until we tell you otherwise, with 30 days' notice."),
    _section("10. Ending the agreement",
             "You can stop at any time. We can end the agreement with 30 days' notice, or at "
             "once if you seriously break it. When it ends, you have 30 days to export your "
             "orders and call history and to ask to move your number, after which we delete "
             "your data (except where the law requires us to keep it) and may release the "
             "number."),
    _section("11. Ownership",
             "You own your content (menu, photos, logo, information). You let us use it to run "
             "the service for you. We own the service and the software. If you send us "
             "feedback, we may use it."),
    _section("12. Disclaimers and limits",
             "The service depends on phone carriers and other providers and is provided \"as "
             "is\", without a guaranteed uptime. Calls can drop and texts can fail; keep another "
             "way for customers to reach you. To the extent the law allows, neither of us is "
             "liable for indirect or consequential losses or lost profits, and our total "
             "liability is limited to the fees you paid in the 12 months before the claim."),
    _section("13. Responsibility for claims",
             "You'll defend us against claims arising from your information (including allergen "
             "and price mistakes), your products and sales, your breach of these terms or the "
             "law, and your instructions to the assistant. We'll defend you against claims that "
             "the service itself infringes someone's intellectual property."),
    _section("14. Changes and notices",
             "We may update these terms. For material changes we'll give you 30 days' notice by "
             "email and in your dashboard, and ask you to accept them again. We'll send notices "
             "by email to the account owner."),
    _section("15. Law",
             "These terms are governed by the laws of Texas. Disputes go to the state or federal "
             "courts in Travis County, Texas."),
])

PRIVACY = "".join([
    _section("What this covers",
             "How {{BRAND}} handles information about the people who use our website and "
             "dashboard (business owners and their staff), and how we handle information about "
             "people who call businesses that use {{BRAND}}."),
    _section("Business owners and staff",
             "When you sign in with Google we receive your name and email address, and use them "
             "only to create your account, sign you in and contact you about the service. We "
             "record what you change in your account, when you accepted our terms, and basic "
             "analytics about how the website is used (with text and inputs masked). We don't "
             "sell your information or use your Google data for advertising."),
    _section("People who call a business",
             "When you call a business that uses {{BRAND}}, an AI assistant answers on the "
             "business's behalf and tells you so at the start of the call. What you say is "
             "transcribed as you speak so the assistant can respond; the transcript, your phone "
             "number, your name if you give it, and your order are kept for the business. We "
             "don't record call audio, identify you by your voice, sell your information, or "
             "train AI models on your call. If you ask for a payment link, we text it to you; "
             "reply STOP to stop texts. To see or delete your information, contact the business "
             "you called, or us."),
    _section("Who processes information for us",
             "We use these providers to run the service:"),
    _list([f"{n}: {d}" for n, d in SUBPROCESSORS]),
    _section("Keeping and deleting information",
             "Businesses can ask us to delete their data, and we delete it after an account "
             "closes, except where the law requires us to keep it."),
    _section("Children",
             "The service isn't directed at children under 13, and we don't knowingly collect "
             "their information."),
    _section("Contact", f"Questions or requests: {CONTACT}."),
])

GO_LIVE = "".join([
    _p("These terms apply when you take a business's phone line live, in addition to the "
       "Terms of Service."),
    _section("1. Your information is accurate",
             "Your menu or catalog, prices, hours, taxes, allergens and ingredients are accurate, "
             "and you keep them up to date. If you're not sure about allergens or ingredients "
             "for an item, say so in the item's description so the assistant tells callers to "
             "check with your staff. The AI repeats what you entered and can mishear or make "
             "mistakes, so check orders in your dashboard."),
    _section("2. Callers are told about the AI",
             "Every call starts by telling callers they're talking to an AI assistant and that "
             "the call is transcribed. You won't remove this notice, tell callers they're "
             "talking to a person, or use a persona that imitates a real person. If your state "
             "or industry requires any other notice, you'll give it."),
    _section("3. Not for emergencies",
             "The number can't reach 911 or emergency services. Don't present it as an "
             "emergency or urgent line, and keep another way for callers to reach your staff."),
    _section("4. Your number",
             "{{BRAND}} buys the number from its carrier and assigns it to you while you're a "
             "customer; it isn't transferred to you. When you leave, you can ask in writing to "
             "move (port) it to another provider within 30 days, subject to carrier rules and "
             "any carrier fees; after that it may be released and reassigned. If you forward "
             "your existing line to the number, your own number stays with your carrier and "
             "you're responsible for turning the forwarding off."),
    _section("5. Texts and your business identity",
             "Texts to callers are about their order only (payment links, confirmations, payment "
             "received), sent when the caller asks for them, and never marketing. Phone carriers "
             "require businesses that send texts to be registered. You authorize {{BRAND}} to "
             "register your business with them using the legal name, address and tax ID you "
             "give us, and you confirm those details are accurate."),
    _section("6. Allowed businesses and products",
             "Your business and products are allowed under the Acceptable Use Policy in our "
             "Terms of Service. You handle age-restricted items (such as alcohol and tobacco, "
             "including ID checks at pickup), sales tax, permits, food safety and refunds. You "
             "are the seller; {{BRAND}} isn't a party to your sales."),
    _section("7. Fees",
             "Your plan's monthly price and per-minute usage apply from the day the line goes "
             "live, plus any carrier or registration fees we pass on at cost. Your plan renews "
             "monthly until you cancel."),
])

DOCS = {
    "terms": ("Terms of Service", TERMS_VERSION, TERMS),
    "privacy": ("Privacy Policy", TERMS_VERSION, PRIVACY),
    "go-live": ("Go-live terms", GO_LIVE_VERSION, GO_LIVE),
}


def _branded(text: str) -> str:
    """The documents say {{BRAND}} where the product's name goes (brand.py). They're built
    HTML-escaped, so the name is escaped too."""
    return text.replace("{{BRAND}}", html.escape(brand.name()))


def public() -> dict:
    """What the web app needs to show the checkboxes."""
    return {"terms_version": TERMS_VERSION, "go_live_version": GO_LIVE_VERSION, "draft": DRAFT,
            "go_live_summary": [s.replace("{{BRAND}}", brand.name()) for s in GO_LIVE_SUMMARY], "business_types": BUSINESS_TYPES,
            "links": {k: f"/legal/{k}" for k in DOCS}}


def _page(title: str, version: str, body: str) -> str:
    banner = ("<div class=draft>Draft, pending legal review. This wording may change before "
              "{{BRAND}} launches.</div>") if DRAFT else ""
    nav = " · ".join(f"<a href='/legal/{k}'>{html.escape(t)}</a>" for k, (t, _, _) in DOCS.items())
    return (
        "<!doctype html><html lang=en><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        f"<title>{html.escape(title)} · {{{{BRAND}}}}</title>"
        "<style>body{font:16px/1.6 system-ui,sans-serif;max-width:720px;margin:0 auto;padding:24px 16px;"
        "color:#1d1d1f;background:#fff}h1{font-size:28px;margin:8px 0 4px}h2{font-size:18px;margin-top:28px}"
        ".meta{color:#666;font-size:14px}.draft{background:#fff4d6;border:1px solid #e8c766;border-radius:8px;"
        "padding:10px 14px;margin:16px 0}a{color:#0b57d0}nav{font-size:14px;margin-bottom:12px}"
        "@media (prefers-color-scheme:dark){body{background:#151517;color:#e8e8ea}.meta{color:#aaa}"
        ".draft{background:#3a3115;border-color:#7a6420}a{color:#8ab4f8}}</style>"
        f"<nav><a href='/'>{{{{BRAND}}}}</a> · {nav}</nav><h1>{html.escape(title)}</h1>"
        f"<div class=meta>Version {html.escape(version)}</div>{banner}{body}"
        f"<p class=meta>Questions: {html.escape(CONTACT)}</p></html>")


@router.get("/legal", response_class=HTMLResponse)
async def legal_index() -> HTMLResponse:
    body = "<ul>" + "".join(
        f"<li><a href='/legal/{k}'>{html.escape(t)}</a></li>" for k, (t, _, _) in DOCS.items()) + "</ul>"
    return HTMLResponse(_branded(_page("Legal", TERMS_VERSION, body)))


@router.get("/legal/{doc}", response_class=HTMLResponse)
async def legal_doc(doc: str) -> HTMLResponse:
    if doc not in DOCS:
        return HTMLResponse(_page("Not found", "-", _p("There's no such document.")), status_code=404)
    title, version, body = DOCS[doc]
    return HTMLResponse(_branded(_page(title, version, body)))
