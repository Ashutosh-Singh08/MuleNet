"""Pull phone numbers, UPI IDs, bank accounts and amounts out of complaint text."""
import re
from typing import NamedTuple


class Entity(NamedTuple):
    kind: str    # "upi", "phone" or "account"
    value: str   # normalised, so different spellings of one ID match
    role: str    # "suspect", "own" (the victim's) or "official" (a real helpline)
    start: int   # position in the text, for highlighting
    end: int


# A UPI ID has no dot after the "@", which keeps email addresses out.
UPI = re.compile(r"(?<![\w.\-])[A-Za-z0-9][\w.\-]+@[A-Za-z]{2,}(?![\w\-])(?!\.[A-Za-z])")
# Bank accounts need a label, otherwise any long number would qualify.
ACCOUNT = re.compile(
    r"\b(?:account|a/c|ac|acc|acct|khata)\b\.?\s*(?:number|no\b\.?|num\b)?\s*(?:is\b|:|-|#)?\s*"
    r"(\d{4}(?:[ -]\d{4}){1,3}(?!\d)|\d{9,18}(?!\d))", re.IGNORECASE)
# Transaction references are unique to one payment, so they are never linked on.
REFERENCE = re.compile(
    r"\b(?:UTR|RRN|ref(?:erence)?|txn|transaction id)\b\s*(?:number|no\b\.?|id\b)?\s*"
    r"(?:is\b|:|-|#)?\s*(\d{12})(?!\d)", re.IGNORECASE)
PHONE = re.compile(r"(?<![\d@])(?:\+?91[\s-]?|0)?([6-9]\d{4}[\s-]?\d{5})(?![\d@])")
AMOUNT = re.compile(r"(?:₹|\bRs\b\.?|\bINR\b)\s*(\d[\d,]*)", re.IGNORECASE)

OWN = re.compile(
    r"\b(?:my|mera|meri)\s+(?:own\s+)?(?:mobile|phone|contact|upi|account|a/c|khata|number|no\b\.?)"
    r"(?:\s+(?:number|no\.?|id))?\s*(?:is|hai|:|-)?\s*$", re.IGNORECASE)
# "official" is required: scammers often call themselves "customer care".
OFFICIAL = re.compile(
    r"\bofficial\b[^.\d]{0,30}\b(?:helpline|customer care)\b[^.\d]{0,20}$", re.IGNORECASE)


def _role(text, start):
    before = text[max(0, start - 60):start]
    if OWN.search(before):
        return "own"
    if OFFICIAL.search(before):
        return "official"
    return "suspect"


def extract(text):
    """Return the identifiers found in `text`, in order of appearance."""
    found, taken = [], []

    def add(kind, value, start, end):
        if any(start < e and end > s for s, e in taken):
            return
        taken.append((start, end))
        found.append(Entity(kind, value, _role(text, start), start, end))

    taken += [m.span(1) for m in REFERENCE.finditer(text)]
    for m in UPI.finditer(text):
        add("upi", m.group().lower(), *m.span())
    for m in ACCOUNT.finditer(text):
        add("account", re.sub(r"\D", "", m.group(1)), *m.span(1))
    for m in PHONE.finditer(text):
        add("phone", re.sub(r"\D", "", m.group(1)), *m.span())
    return sorted(found, key=lambda e: e.start)


def amount_lost(text):
    """Largest rupee amount mentioned, or 0. A rough figure, not an audited loss."""
    return max((int(m.group(1).replace(",", "")) for m in AMOUNT.finditer(text)), default=0)
