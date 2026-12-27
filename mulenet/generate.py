"""Create fake complaints with hidden rings.

Every name, number and ID here is randomly generated. The `truth` field records
which ring a complaint really belongs to. The linker never reads it; it is only
used to measure how accurate the linking was.
"""
import random
from datetime import date, timedelta

# (ring name, number of complaints, UPI IDs, phone numbers, bank accounts)
RINGS = [("R1", 37, 4, 4, 3), ("R2", 18, 2, 3, 2), ("R3", 11, 2, 2, 1), ("R4", 6, 1, 1, 1)]

STATES = ["Delhi", "Maharashtra", "Karnataka", "Uttar Pradesh", "Rajasthan",
          "West Bengal", "Tamil Nadu", "Gujarat", "Bihar", "Telangana"]
BANKS = ["SBIN", "HDFC", "ICIC", "PUNB", "BARB", "UTIB"]
HANDLES = ["ybl", "okaxis", "oksbi", "paytm", "okhdfcbank", "ibl"]
NAMES = ["rahul", "amit", "priya", "suresh", "neha", "vikas", "pooja", "arjun",
         "kiran", "deepak", "sunita", "manoj", "ravi", "anita", "sanjay"]

STORIES = {
    "en": [
        "I got a call saying my bank KYC had expired and my account would be blocked.",
        "A caller claiming to be a police officer said I was under digital arrest.",
        "I joined a Telegram group offering part time work for rating hotels.",
        "I received a message that my electricity would be disconnected tonight.",
        "Someone on WhatsApp promised to double my money through stock trading.",
        "I was told a parcel in my name contained illegal items.",
    ],
    "hi": [
        "Mujhe call aaya ki mera KYC expire ho gaya hai aur account band ho jayega.",
        "Ek aadmi ne police ban kar bola ki aap digital arrest mein ho.",
        "Telegram par part time job ka offer aaya tha, hotel rating karne ka.",
        "Message aaya ki aaj raat bijli kat jayegi.",
        "WhatsApp par kisi ne share trading mein paisa double karne ka bola.",
        "Phone aaya ki aapke naam ke parcel mein galat saman mila hai.",
    ],
}
PAY_UPI = {
    "en": ["I paid {amount} to UPI ID {id}.", "They made me send {amount} to {id}."],
    "hi": ["Maine {amount} is UPI par bheje: {id}.", "Unhone {id} par {amount} mangwaye."],
}
PAY_ACCOUNT = {
    "en": ["I transferred {amount} to account number {id}, IFSC {ifsc}.",
           "The money {amount} went to A/c no. {id} (IFSC {ifsc})."],
    "hi": ["Maine {amount} account number {id} mein transfer kiye, IFSC {ifsc}.",
           "Paisa {amount} is khata no {id} mein gaya, IFSC {ifsc}."],
}
PHONE = {
    "en": ["The caller's number was {id}.", "He contacted me from {id}.",
           "Their fake customer care number is {id}."],
    "hi": ["Caller ka number {id} tha.", "Usne {id} se phone kiya.",
           "Nakli customer care number {id} hai."],
}
OWN_PHONE = {"en": "My number is {id}.", "hi": "Mera number {id} hai."}
HELPLINE = {
    "en": "Later I called the official bank helpline {id}.",
    "hi": "Baad mein maine bank ke official helpline {id} par call kiya.",
}
# Genuine things that unrelated victims mention. Linking on them is a mistake.
SHOP = {
    "en": "The same week I had also paid {id} for groceries.",
    "hi": "Usi hafte maine {id} ko ration ke paise bhi diye the.",
}
COURIER = {
    "en": "A delivery person on {id} had also called that day.",
    "hi": "Us din delivery wale ka {id} se bhi phone aaya tha.",
}


def _digits(rng, n):
    return "".join(rng.choice("0123456789") for _ in range(n))


def _phone(rng):
    return rng.choice("6789") + _digits(rng, 9)


def _upi(rng):
    return f"{rng.choice(NAMES)}{rng.choice(['.', ''])}{_digits(rng, 3)}@{rng.choice(HANDLES)}"


def _account(rng):
    return str(rng.randint(1, 9)) + _digits(rng, 11)


def _typo(rng, value):
    """Change one digit, the way a victim copying a number might."""
    spots = [i for i, ch in enumerate(value) if ch.isdigit() and i > 0]
    i = rng.choice(spots)
    return value[:i] + rng.choice([d for d in "0123456789" if d != value[i]]) + value[i + 1:]


def _write_phone(rng, p):
    return rng.choice([p, f"+91 {p}", f"+91-{p}", f"0{p}", f"{p[:5]} {p[5:]}"])


def _write_upi(rng, u):
    return rng.choice([u, u, u.upper(), u.capitalize()])


def _write_account(rng, a):
    return rng.choice([a, a, f"{a[:4]} {a[4:8]} {a[8:]}"])


def _write_amount(rng, n):
    return rng.choice([f"Rs {n:,}", f"Rs. {n}", f"₹{n:,}"])


def generate(total=200, seed=7, typo_rate=0.05):
    """Return `total` complaints (at least 72) as a list of dicts."""
    ring_total = sum(r[1] for r in RINGS)
    if total < ring_total:
        raise ValueError(f"total must be at least {ring_total}")
    rng = random.Random(seed)
    helpline, shop, courier = _phone(rng), "citymart.store@okaxis", _phone(rng)

    plans = []  # one entry per complaint: (truth, pool of suspect identifiers, state pool)
    for name, size, n_upi, n_phone, n_account in RINGS:
        pool = {
            "upi": [_upi(rng) for _ in range(n_upi)],
            "phone": [_phone(rng) for _ in range(n_phone)],
            "account": [_account(rng) for _ in range(n_account)],
        }
        states = rng.sample(STATES, rng.randint(3, 6))
        plans += [(name, pool, states) for _ in range(size)]
    for i in range(total - ring_total):
        pool = {"upi": [_upi(rng)], "phone": [_phone(rng)], "account": [_account(rng)]}
        plans.append((f"lone-{i}", pool, STATES))
    rng.shuffle(plans)

    courier_hits = set(rng.sample([i for i, p in enumerate(plans) if p[0].startswith("lone")],
                                  min(3, total - ring_total)))

    complaints = []
    for i, (truth, pool, states) in enumerate(plans):
        lang = rng.choice(["en", "hi"])
        amount = _write_amount(rng, rng.randrange(2000, 90000, 500))

        def noisy(value):
            return _typo(rng, value) if rng.random() < typo_rate else value

        parts = [rng.choice(STORIES[lang])]
        pay_kind = rng.choice(["upi", "upi", "account"])
        pay_id = noisy(rng.choice(pool[pay_kind]))
        if pay_kind == "upi":
            parts.append(rng.choice(PAY_UPI[lang]).format(amount=amount, id=_write_upi(rng, pay_id)))
        else:
            ifsc = rng.choice(BANKS) + "0" + _digits(rng, 6)
            parts.append(rng.choice(PAY_ACCOUNT[lang]).format(
                amount=amount, id=_write_account(rng, pay_id), ifsc=ifsc))
        if rng.random() < 0.75:
            phone = noisy(rng.choice(pool["phone"]))
            parts.append(rng.choice(PHONE[lang]).format(id=_write_phone(rng, phone)))
        parts.append(f"UTR {_digits(rng, 12)}.")
        if rng.random() < 0.20:
            parts.append(OWN_PHONE[lang].format(id=_write_phone(rng, _phone(rng))))
        if rng.random() < 0.12:
            parts.append(HELPLINE[lang].format(id=helpline))
        if rng.random() < 0.10:
            parts.append(SHOP[lang].format(id=shop))
        if i in courier_hits:
            parts.append(COURIER[lang].format(id=courier))

        complaints.append({
            "id": f"C{i + 1:04d}",
            "date": str(date(2026, 12, 20) - timedelta(days=rng.randrange(90))),
            "state": rng.choice(states),
            "text": " ".join(parts),
            "truth": truth,
        })
    return complaints
