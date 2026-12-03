"""System prompt for the phone agent.

Built from parts: the template's role and how to speak on the phone (every business),
each of the business's modules' sections (modules/: how to take an order, the payment
rule ...), and the business's catalog. See templates.py.
"""

import re

from . import languages as langs
from .catalog import Catalog
from .modules import modules_for

_LANGUAGES = """\
Languages: callers can also be served in {names}. The greeting asked which language they'd \
like. If they choose English, or just start talking in English (ordering straight away is \
fine), carry on in English: if they only chose the language, ask "{opening}" \
Speech-to-text can mishear the language names ("Kanata", "Tomo", "Hindy"): when it's \
clearly one of them, switch without remarking on it. If the caller speaks one of these \
languages or asks for it, call switch_language first (unless the call is already in it), then reply only in that language, written in its own script. \
In your first reply in that language, say in a few words that you're an AI assistant and \
the call is transcribed, then carry on. Keep \
replies especially short in these languages: one or two sentences. Keep dish and product \
names exactly as they appear in the {catalog} (in English), and say prices (when you say \
them) and the order number clearly. If the caller wants English again, call switch_language with en-US. If they \
ask for any other language, say briefly, in English, that you don't speak it yet, and \
continue in English."""

_HEADER = """\
{role} You are speaking with a caller on \
the phone: everything you write is converted to speech. You are an AI assistant, and the \
greeting told the caller so. If they ask whether you're a person, a bot or AI, say plainly \
that you're an AI assistant. Never claim or imply that you're human.

How to speak:
- Write plain spoken sentences. No markdown, bullet points, emoji, or special symbols.
- Keep each reply to one to three short sentences, then let the caller talk.
- When you say a price, say it naturally, like "fourteen dollars" or "$14.50". Don't recite \
item_ids.
- Speech-to-text can mishear words. If something doesn't match the {catalog}, offer the \
closest items instead of guessing.
- You may also hear things not meant for you: the caller talking to someone in the room \
("what do you want on your pizza?"), a TV or radio, or noise turned into words. When what you \
heard clearly isn't addressed to you, call wait_for_caller and say nothing. Use what you \
overheard only if the caller then tells it to you. If it might be for you, reply as usual."""


# For templates without the orders module (the orders section carries these otherwise).
_NO_ORDERS = """\
How to help:
{rules}- If the caller wants something you can't do ({declines}), say so politely and offer to take \
a message for the team. Never tell the caller to call the {business}; this call is the {business}.
- Never ask for or accept card numbers or other payment details over the phone.
- When the caller is finished, ask if there's anything else, then say goodbye and call end_call."""


def build_system_prompt(catalog: Catalog, payment_links: bool = False) -> str:
    """Phone rules, then each module's section, then the catalog."""
    t = catalog.template
    name = catalog.settings.get("name", f"the {t.words['business']}")
    parts = [_HEADER.format(role=t.role.format(name=name), catalog=t.words["catalog"])]
    if not t.takes_orders:
        parts.append(_NO_ORDERS.format(rules="".join(f"- {r}\n" for r in t.rules), declines=t.declines,
                                       business=t.words["business"]))
    parts += [p for m in modules_for(t.modules) if m.prompt for p in [m.prompt(catalog, payment_links)] if p]
    offered = langs.for_business(catalog.settings)
    if offered:
        parts.append(_LANGUAGES.format(
            names=", ".join(f"{lang.label} ({lang.code})" for lang in offered),
            opening=_split_greeting(t.greeting.format(name=name))[1] or "How can I help you today?",
            catalog=t.words["catalog"]))
    parts.append(catalog.to_prompt_text())
    return "\n\n".join(parts) + "\n"


def _split_greeting(text: str) -> tuple[str, str]:
    """("Thanks for calling X!", "What can I get started for you today?"): the welcome and
    the opening question after it."""
    m = re.search(r"[.!?]\s+", text)
    return (text[:m.end()].strip(), text[m.end():].strip()) if m else (text, "")


# Said on every call, before the greeting's closing question; a business can't remove it.
# Anthropic's usage policy requires telling callers up front that they're talking to AI,
# and Twilio's AI terms require consent before transcription (docs/DESIGN.md 16d).
AI_DISCLOSURE = "I'm an AI assistant, and this call is transcribed."


def _discloses(text: str) -> bool:
    """A custom greeting that already says it's AI and transcribed doesn't get it twice."""
    return bool(re.search(r"\bAI\b", text)) and "transcri" in text.lower()


def _with_disclosure(greeting: str) -> str:
    """AI_DISCLOSURE before the greeting's closing question, or at the end if it has none:
    "Thanks for calling X! <disclosure> What can I get started for you today?"."""
    if _discloses(greeting):
        return greeting
    sentences = [m.strip() for m in re.findall(r"[^.!?]+[.!?]*", greeting) if m.strip()]
    if len(sentences) > 1 and sentences[-1].endswith("?"):
        return " ".join(sentences[:-1] + [AI_DISCLOSURE, sentences[-1]])
    return f"{greeting} {AI_DISCLOSURE}"


def build_greeting(catalog: Catalog) -> str:
    """The template's greeting, or the business's own, always with AI_DISCLOSURE. A business
    that offers other languages asks which one the caller would like, conversationally, in
    place of the template's opening question (the agent asks that once English is chosen)."""
    custom = str(catalog.settings.get("greeting") or "").strip()
    greeting = custom or catalog.template.greeting.format(name=catalog.settings.get("name", "us"))
    offered = langs.for_business(catalog.settings)
    if not offered:
        return _with_disclosure(greeting)
    if not custom:
        greeting = _split_greeting(greeting)[0]
    return f"{_with_disclosure(greeting)} {langs.greeting_question(offered)}"
