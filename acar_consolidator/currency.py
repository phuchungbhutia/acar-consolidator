"""Currency normalisation (SKILL.md rule 1).

Canonical form: ``₹`` + Indian comma grouping (``₹1,25,000``).
``Rs.``, ``INR``, trailing ``/-`` and trailing ``.00`` are stripped.

Safety rule: an amount whose comma grouping is neither valid Indian
grouping nor a plain integer is AMBIGUOUS (dropped/extra digit, OCR
error). It is never silently "corrected" - the original token is kept
verbatim and returned as a flag for manual verification against the
source voucher/record. This covers the known CARR 2026 defects:
``68,8000/-``, ``Rs. 0,000/-``, ``3.72.000``, ``211,14,271/-``.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

PLAIN_INT_RE = re.compile(r"^\d+$")
INDIAN_INT_RE = re.compile(r"^\d{1,2}(,\d{2})*,\d{3}$")
NUMBER_TOKEN = r"\d[\d,]*\.?\d*"
AMOUNT_WITH_MARKER_RE = re.compile(
    r"(?:Rs\.?|INR|₹)\s*(" + NUMBER_TOKEN + r")\s*(?:/-)?", re.IGNORECASE
)
AMOUNT_SLASH_ONLY_RE = re.compile(r"(\d[\d,]*\.?\d*)/-")
ANY_NUMBER_RE = re.compile(r"\d[\d,]*\.?\d*")


def format_indian_int(value: int) -> str:
    """Format an integer with Indian grouping: 12345678 -> '1,23,45,678'."""
    sign = "-" if value < 0 else ""
    digits = str(abs(int(value)))
    if len(digits) <= 3:
        return sign + digits
    head, last3 = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts + [last3])


def _split_paise(token: str) -> tuple[str, str]:
    if "." in token:
        whole, frac = token.split(".", 1)
        return whole, frac
    return token, ""


def is_valid_grouping(token: str) -> bool:
    """True if the integer part is plain or valid Indian grouping."""
    whole, _ = _split_paise(token)
    return bool(PLAIN_INT_RE.match(whole) or INDIAN_INT_RE.match(whole))


def canonical_amount(token: str) -> str | None:
    """Return '₹…' canonical string, or None if grouping is ambiguous.

    Trailing '.00' is stripped; genuine paise are kept (2 decimals).
    """
    whole, frac = _split_paise(token)
    if not is_valid_grouping(token):
        return None
    rupees = int(whole.replace(",", ""))
    text = "₹" + format_indian_int(rupees)
    if frac and set(frac) != {"0"}:
        text += "." + (frac + "00")[:2]
    return text


def _flag(found: str, reason: str) -> dict:
    return {
        "found": found,
        "reason": reason,
        "action": "kept verbatim - verify against source record [CHECK]",
    }


def scan_malformed_figures(text: str) -> list[dict]:
    """Flag every comma/decimal-bearing number token with bad grouping.

    Sentence punctuation is trimmed first (``…in 2025.`` / ``…2003,`` must
    not become figures), and comma tokens need at least 5 digits so
    years and small counts are not flagged.
    """
    flags: list[dict] = []
    seen: set[str] = set()

    def _add(token: str, reason: str) -> None:
        if token not in seen:
            seen.add(token)
            flags.append(_flag(token, reason))

    for match in ANY_NUMBER_RE.finditer(text):
        token = match.group(0).rstrip(".,")
        if not token:
            continue
        if token.count(".") > 1 and re.search(r"\d\.\d", token):
            # internal extra dots, e.g. 3.72.000 (dates 21.09.2024 excluded below)
            if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", token):
                continue
            if sum(ch.isdigit() for ch in token) >= 5:
                _add(token, "malformed decimal grouping")
            continue
        if "," not in token:
            continue
        whole, _frac = _split_paise(token)
        digits = whole.replace(",", "")
        if len(digits) < 5 and not whole.startswith("0,"):
            continue
        if not is_valid_grouping(token):
            _add(token, "comma grouping is neither plain nor valid Indian grouping")
        elif whole.startswith("0") and len(digits) > 1:
            _add(token, "leading zero in grouped amount")
    return flags


def normalize_currency(text: str) -> tuple[str, list[dict]]:
    """Normalise every marked amount in ``text`` to ₹ Indian format.

    Returns (new_text, flags). Ambiguous amounts stay verbatim.
    Bare comma numbers without Rs./₹ (e.g. ``68,8000/-``) are detected
    and flagged, not rewritten.
    """
    flags: list[dict] = []

    def _repl(match: re.Match) -> str:
        raw_token = match.group(1)
        token = raw_token.rstrip(".")
        canon = canonical_amount(token)
        if canon is None:
            flags.append(_flag(match.group(0), "ambiguous comma grouping"))
            return match.group(0)
        # Preserve a sentence-ending period swallowed by the token match
        # ("…supports only Rs. 98,500." -> "…₹98,500.")
        if raw_token.endswith(".") and not re.search(r"\.\d+$", raw_token):
            canon += "."
        return canon

    out = AMOUNT_WITH_MARKER_RE.sub(_repl, text)
    out = AMOUNT_SLASH_ONLY_RE.sub(_repl, out)
    for flag in scan_malformed_figures(text):
        if flag not in flags:
            flags.append(flag)
    # De-duplicate identical flags while preserving order
    deduped: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()
    for flag in flags:
        key = (flag["found"], flag["reason"])
        if key not in seen_keys:
            seen_keys.add(key)
            deduped.append(flag)
    return out, deduped


def parse_rupee_value(token: str) -> Decimal | None:
    """Parse a (possibly comma-grouped) token to Decimal rupees, or None."""
    cleaned = token.replace(",", "").replace("₹", "").strip()
    cleaned = re.sub(r"(?i)^(rs\.?|inr)\s*", "", cleaned)
    cleaned = cleaned.removesuffix("/-").strip()
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def first_amount_in(text: str) -> Decimal | None:
    """First valid (unambiguously grouped) ₹/Rs. amount in text, if any."""
    for match in AMOUNT_WITH_MARKER_RE.finditer(text):
        value = parse_rupee_value(match.group(1))
        if value is not None and canonical_amount(match.group(1).rstrip(".")):
            return value
    return None


def to_crore(rupees: Decimal | float) -> float:
    return round(float(rupees) / 1e7, 2)


def format_crore(rupees: Decimal | float) -> str:
    """₹ Crore with 2 decimals, Indian grouping on the integer part."""
    value = to_crore(rupees)
    whole, frac = f"{abs(value):.2f}".split(".")
    sign = "-" if value < 0 else ""
    return f"₹{sign}{format_indian_int(int(whole))}.{frac} Cr"


def format_lakh_or_crore(rupees: Decimal | float) -> str:
    amount = float(rupees)
    if abs(amount) >= 1e7:
        return format_crore(amount)
    lakhs = amount / 1e5
    return f"₹{lakhs:,.2f} Lakh"


def format_table_rupees(rupees: Decimal | float) -> str:
    """Exact-rupee cell for Appendices II-V (Indian commas, no ₹ sign)."""
    value = Decimal(str(rupees))
    if value == value.to_integral_value():
        return format_indian_int(int(value))
    whole = int(abs(value))
    paise = int(round((abs(value) - whole) * 100))
    sign = "-" if value < 0 else ""
    return f"{sign}{format_indian_int(whole)}.{paise:02d}"
