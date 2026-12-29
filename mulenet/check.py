"""Check one person's message or story for the warning signs of common frauds.

These are hand-written rules, not a trained model, so every result can be explained.
"No warning signs" never means a message is safe.
"""
import re
from typing import NamedTuple

from .extract import extract


class Sign(NamedTuple):
    points: int     # 3 is enough for high risk on its own, 2 for medium
    title: str
    why: str
    pattern: re.Pattern
    advice: bool = False  # ignore it when phrased as advice: "never share your OTP"


def _sign(points, title, why, pattern, advice=False):
    return Sign(points, title, why, re.compile(pattern, re.IGNORECASE), advice)


_SECRET = r"(?:otp|upi pin|atm pin|pin|cvv|password)"

SIGNS = [
    _sign(3, "Asks for your OTP, PIN or password",
          "Banks and police never ask for these. A delivery OTP is fine only when the parcel is in your hand.",
          rf"\b(?:share|send|tell|give|provide|forward|batao|bataiye|bhejo)\b[^.!?\n]{{0,40}}\b{_SECRET}\b"
          rf"|\b{_SECRET}\b[^.!?\n]{{0,30}}\b(?:share|send|tell|batao|bataiye|bhejo|maanga|manga)\b"
          rf"|\b(?:asked|asking|asks)\s+(?:me\s+)?(?:for\s+)?(?:my\s+|the\s+|an\s+)?{_SECRET}\b"
          r"|\b(?:share|send|tell|give|read out|wants?|asked for|asking for|batao)\b[^.!?\n]{0,30}"
          r"\b(?:(?:6|six)[\s-]?digit (?:code|number)|verification code)\b", True),
    _sign(3, "Wants control of your phone",
          "Screen-sharing apps and APK files let a stranger see your messages and bank apps.",
          r"\b(?:any ?desk|team ?viewer|quick ?support|rust ?desk)\b|\.apk\b|\bapk\s+(?:file|app)\b"
          r"|\bshare\s+(?:your\s+)?screen\b", True),
    _sign(3, "Says you must pay or enter a PIN to receive money",
          "You never need to scan a code or enter your UPI PIN to receive money.",
          r"\b(?:scan|enter\s+(?:your\s+|the\s+)?(?:upi\s+)?pin|approve)\b[^.!?\n]{0,50}\b(?:receive|refund|get\s+(?:the\s+|your\s+)?(?:money|payment|cashback))\b"
          r"|\b(?:receive|refund)\b[^.!?\n]{0,50}\b(?:scan|upi pin|enter\s+(?:your\s+|the\s+)?pin|qr)\b", True),
    _sign(3, "Talks about a digital arrest",
          "There is no such thing as a digital arrest in Indian law.",
          r"\bdigital(?:ly)?[\s-]+arrest(?:ed)?\b"),
    _sign(3, "Promises to multiply your money",
          "No real investment can guarantee high returns.",
          r"\bdouble\s+(?:your\s+|my\s+|the\s+)?money\b|\b(?:paisa|paise)\s+double\b"
          r"|\b(?:guaranteed|assured)\b[^.!?\n]{0,25}\b(?:returns?|profits?|income)\b"
          r"|\b\d+\s?%[^.!?\n]{0,20}\b(?:daily|per day|weekly|guaranteed)\b"),
    _sign(2, "Claims to be police or a government agency",
          "Real officers do not settle cases over a phone or video call, or ask you to send money.",
          r"\b(?:caller|called|calling|video call|call)\b[^.!?\n]{0,60}\b(?:police|cbi|customs|narcotics|trai|enforcement directorate)\b"
          r"|\b(?:police|cbi|customs|narcotics|trai)\b[^.!?\n]{0,40}\b(?:officer|called|calling|video call|ban kar|se call)\b"
          r"|\barrest warrant\b|\bpolice\s+ne\b[^.!?\n]{0,30}\b(?:call|phone)\b"),
    _sign(2, "Threatens to block, cut off or arrest",
          "Fear is used to make you act before you can check.",
          r"\b(?:(?:will|would|shall)\s+(?:be|get)|has been|is being|going to be)\s+(?:\w+ly\s+)?"
          r"(?:blocked|suspended|disconnected|deactivated|frozen|cut(?:\s+off)?|closed|arrested)\b"
          r"|\b(?:band ho\s?(?:jayega|jaega|jaayega|jayegi)|bijli kat|arrest ho|under arrest|legal action)\b"),
    _sign(2, "Asks you to update or verify KYC",
          "A KYC link or call from a stranger is a very common trick.",
          r"\bkyc\b[^.!?\n]{0,40}(?:expir|pending|block|suspend|band)\w*"
          r"|\bkyc\b\s+(?:update|verification)\s+(?:required|needed|karo|karein)"
          r"|\b(?:update|verify|complete)\b[^.!?\n]{0,25}\bkyc\b"),
    _sign(2, "Says you have won something",
          "You cannot win a draw you never entered.",
          r"\byou(?:'ve| have)? won\b|\b(?:lottery|lucky draw|jackpot|kbc)\b|\bwon\b[^.!?\n]{0,30}\bprize\b"),
    _sign(2, "Asks for a fee first",
          "Paying a fee to get a job, loan, prize or parcel is a common trick.",
          r"\b(?:processing|registration|release|verification|clearance|activation|joining)\s+(?:fee|charge)s?\b"
          r"|\b(?:security deposit|customs (?:duty|fee)|refundable (?:deposit|amount))\b"),
    _sign(2, "Offers easy money for small tasks",
          "Task scams pay a little at first, then ask for bigger deposits.",
          r"\bpart[\s-]?time\b[^.!?\n]{0,40}\b(?:job|work|offer|earn)\w*"
          r"|\bwork from home\b[^.!?\n]{0,60}(?:\bearn\b|\bincome\b|₹|\brs\b)"
          r"|\bearn\b[^.!?\n]{0,30}\b(?:daily|per day|a day)\b"),
    _sign(2, "Asks you to keep it secret",
          "Scammers try to stop you from asking someone you trust.",
          r"\b(?:don'?t|do not)\s+(?:tell|inform)\s+(?:anyone|anybody|your family)\b"
          r"|\bkeep\s+(?:this|it)\s+(?:a\s+)?(?:secret|confidential)\b|\bstay on (?:the )?(?:video )?call\b"),
    _sign(1, "Rushes you", "A tight deadline leaves no time to check.",
          r"\b(?:today|tonight|immediately|urgent(?:ly)?|right now|turant|aaj raat|within \d+\s*(?:hours?|hrs?|minutes?|mins?))\b"),
    _sign(1, "Asks you to send money", "Check who you are paying before you send anything.",
          r"\b(?:pay|send|transfer|deposit|bhejo|bhej do)\b[^.!?\n]{0,40}(?:₹|\brs\b|\binr\b|\b(?:rupees|money|paise|paisa|amount)\b)"
          r"|\b(?:asked|told|forced)\s+(?:me\s+)?to\s+(?:pay|send|transfer|deposit)\b"
          r"|\b(?:paise|paisa)\b[^.!?\n]{0,20}\b(?:bhejo|bhejiye|bhej do|transfer karo)\b", True),
    _sign(1, "Asks you to install an app", "Install apps only from your phone's official app store.",
          r"\b(?:install|download)\b[^.!?\n]{0,30}\bapp\b", True),
    _sign(1, "Contains a link", "Type the official website yourself instead of tapping a link.",
          r"\bhttps?://\S+|\b(?:bit\.ly|tinyurl\.com)/\S+|\bclick\s+(?:on\s+)?(?:the\s+|this\s+)?(?:link|here)\b"),
    _sign(1, "Moves you to a chat group", "Scam groups are full of fake success stories.",
          r"\b(?:telegram|whatsapp)\s+(?:group|channel)\b"),
]

# (name, how it usually works, words that point to it). The first match wins.
SCAMS = [(name, how, re.compile(pattern, re.IGNORECASE)) for name, how, pattern in [
    ("Digital arrest scam",
     "A caller posing as police, CBI or customs says you are in a criminal case, keeps you on a video call and demands money.",
     r"digital(?:ly)?[\s-]+arrest|arrest warrant|\b(?:police|cbi|narcotics)\b|parcel[^.!?\n]{0,60}\b(?:illegal|drugs)\b"),
    ("Electricity bill scam",
     "A message says your power will be cut tonight, then asks you to call a number, pay or install an app.",
     r"\b(?:electricity|bijli|power (?:supply|connection))\b"),
    ("KYC or account block scam",
     "You are told your account, card or SIM will be blocked unless you verify it through a link, app or OTP.",
     r"\bkyc\b|\bpan card\b|\b(?:account|card|sim)\b[^.!?\n]{0,40}\b(?:block|suspend|deactivat|band)\w*"),
    ("Fake job or task scam",
     "You earn small amounts for likes or ratings, then are asked to deposit more to unlock bigger payments.",
     r"\bpart[\s-]?time\b|\bwork from home\b|\btasks?\b|\brating\b|\bjob\b"),
    ("Investment or trading scam",
     "A group or app shows large fake profits. When you try to withdraw, more fees are demanded.",
     r"\b(?:trading|invest\w*|stocks?|crypto|ipo)\b|double\s+(?:your\s+|my\s+)?money|(?:paisa|paise)\s+double"),
    ("Lottery or prize scam",
     "You are told you won, and must pay a fee or tax before receiving the prize.",
     r"\b(?:lottery|lucky draw|jackpot|kbc|prize)\b|\byou(?:'ve| have)? won\b"),
    ("Loan fee scam",
     "An easy loan is offered, but you must first pay processing or insurance fees. The loan never comes.",
     r"\bloan\b"),
    ("Parcel or courier scam",
     "A message says a parcel is stuck and asks for a small fee or your card details.",
     r"\b(?:parcel|courier|customs|delivery)\b"),
    ("Receive-money (QR or PIN) trick",
     "Someone \"sends\" you money with a QR code or request. Entering your PIN actually pays them.",
     r"\b(?:qr|scan|refund|upi pin)\b"),
]]

_ADVICE = re.compile(
    r"\b(?:never|not|don'?t|mat)\s+(?:(?:ever|ask|asks|you|to|for|your|need|have|be|asked)\s+){0,4}$", re.IGNORECASE)
_ADVICE_INSIDE = re.compile(r"\b(?:never|mat|na|not)\b", re.IGNORECASE)
_PAID = re.compile(
    r"\b(?:i|i've|i have)\s+(?:(?!never\b|not\b)\w+\s+)?(?:paid|sent|transferred|lost|deposited)\b"
    r"|\bmoney\s+(?:was|got|has been)\s+(?:deducted|debited|taken)\b"
    r"|\bmaine\b[^.!?\n]{0,60}\b(?:bheje|bhej diye|transfer kiye|pay kiya|diye)\b", re.IGNORECASE)
_EXPOSED = re.compile(
    r"\b(?:i|i've|i have)\s+(?:already\s+)?(?:shared|gave|given|told|entered|installed|downloaded)\b"
    r"[^.!?\n]{0,40}\b(?:otp|pin|cvv|password|any ?desk|team ?viewer|quick ?support|apk|app)\b", re.IGNORECASE)


def _find(sign, text):
    for m in sign.pattern.finditer(text):
        if sign.advice and (_ADVICE.search(text[:m.start()]) or _ADVICE_INSIDE.search(m.group())):
            continue
        return m.group().strip()
    return None


def _linked(text, result):
    """UPI IDs, phones and accounts from `text` that also appear in known complaints."""
    matches, seen = [], set()
    for e in extract(text):
        node = (e.kind, e.value)
        if e.role != "suspect" or node in seen:
            continue
        seen.add(node)
        ids = result.held.get(node) or (set(result.graph[node]) if node in result.graph else set())
        if ids:
            matches.append({"kind": e.kind, "value": e.value, "complaints": sorted(ids),
                            "common": node in result.held})
    return matches


def _actions(level, paid, exposed):
    steps = []
    if paid and level != "low":
        steps.append("Call 1930 now. The sooner you report, the better the chance of holding the money.")
        steps.append("Tell your bank, and report at cybercrime.gov.in. Keep screenshots and the UTR number.")
    if exposed and level != "low":
        steps.append("Ask your bank to block your card and UPI. Remove the app, then change your passwords and PIN.")
    if level == "high":
        steps.append("Do not pay, share any code or install anything. End the call or chat.")
    if level != "low":
        steps.append("Check with the company or bank using a number from its official website or your card.")
        if not paid:
            steps.append("Report the call or message on Chakshu (sancharsaathi.gov.in).")
    else:
        steps.append("This does not mean it is safe. Never share your OTP, PIN or password.")
        steps.append("If money has left your account without your permission, call 1930 and your bank.")
    return steps


def check(text, result):
    """Assess `text`. `result` is the linking result for the known complaints."""
    reasons, points = [], 0
    for sign in SIGNS:
        quote = _find(sign, text)
        if quote:
            points += sign.points
            reasons.append({"title": sign.title, "why": sign.why, "quote": quote})

    # A deadline next to a link is normal in reminders, so the two together are not enough.
    if {r["title"] for r in reasons} == {"Rushes you", "Contains a link"}:
        points = 1

    matches = _linked(text, result)
    # A common item, such as a shop's UPI ID, is shown but not counted against anyone.
    linked = [m for m in matches if not m["common"] and len(m["complaints"]) > 1]
    if linked:
        points += 3
        reasons.insert(0, {
            "title": "Appears in complaints we already have",
            "why": "Other people named the same detail. Treat it as a warning, not proof.",
            "quote": linked[0]["value"]})

    level = "high" if points >= 3 else "medium" if points == 2 else "low"
    scam = None
    if level != "low":
        scam = next(({"name": name, "how": how} for name, how, words in SCAMS if words.search(text)), None)
    paid, exposed = bool(_PAID.search(text)), bool(_EXPOSED.search(text))
    return {
        "level": level,
        "scam": scam,
        "reasons": reasons,
        "matches": matches,
        "actions": _actions(level, paid, exposed),
        "hindi_script": bool(re.search(r"[\u0900-\u097f]", text)),
    }
