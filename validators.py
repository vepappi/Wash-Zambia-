"""Centralized strict input validation helpers for Wash Zambia."""
import math
import re
from datetime import datetime, date

# Zambian mobile network prefix map (local 10-digit 0XX format)
ZAMBIAN_NETWORK_PREFIXES = {
    'Airtel': ('097', '077'),
    'MTN': ('096', '076'),
    'Zamtel': ('095', '075'),
}

ALL_ZAMBIAN_MOBILE_PREFIXES = ('097', '077', '096', '076', '095', '075')

PAYMENT_METHOD_NETWORK = {
    'Airtel Money': 'Airtel',
    'MTN Mobile Money': 'MTN',
    'Zamtel Kwacha': 'Zamtel',
}

ALLOWED_ONLINE_PAYMENT_METHODS = (
    'MTN Mobile Money',
    'Airtel Money',
    'Zamtel Kwacha',
    'Card',
)

ALLOWED_STAFF_PAYMENT_METHODS = (
    'Cash',
    'MTN Mobile Money',
    'Airtel Money',
    'Zamtel Kwacha',
    'Bank Transfer / Card',
    'POS Card',
    'Card',
)

ALLOWED_ORDER_STATUSES = (
    'Pending',
    'In Washing',
    'Drying',
    'Ironing & Pressing',
    'Ready for Collection',
    'Out for Delivery',
    'Completed',
    'Cancelled',
)

ALLOWED_SERVICE_TYPES = ('Standard', 'Express', 'Express (Same-Day)')
ALLOWED_DELIVERY_TYPES = ('Walk-in', 'Pickup & Delivery')
ALLOWED_UNIT_TYPES = ('piece', 'kg', 'pair', 'set')

_EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}$')
_USERNAME_RE = re.compile(r'^[A-Za-z0-9](?:[A-Za-z0-9_.-]{1,28}[A-Za-z0-9])$')
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z\s'.-]{1,99}$")
_CITY_RE = re.compile(r"^[A-Za-z][A-Za-z\s'.-]{1,59}$")
_ORDER_NUM_RE = re.compile(r'^[A-Z0-9-]{3,30}$')
_REFERENCE_RE = re.compile(r'^[A-Za-z0-9._:/ -]{3,60}$')


def normalize_zambian_phone(raw_phone: str) -> str:
    """Normalize a Zambian phone input into local 10-digit 0XXXXXXXXX form if possible."""
    raw = (raw_phone or '').strip()
    if not raw:
        return ''
    if re.search(r'[^0-9+\s()-]', raw):
        return ''
    digits = re.sub(r'\D', '', raw)
    if digits.startswith('260') and len(digits) == 12:
        return '0' + digits[3:]
    if len(digits) == 9 and digits[0] in ('9', '7'):
        return '0' + digits
    return digits


def detect_zambian_network(normalized_phone: str):
    """Return 'Airtel', 'MTN', or 'Zamtel' for a valid 10-digit Zambian mobile number, else None."""
    if len(normalized_phone) != 10 or not normalized_phone.isdigit():
        return None
    prefix = normalized_phone[:3]
    for network, prefixes in ZAMBIAN_NETWORK_PREFIXES.items():
        if prefix in prefixes:
            return network
    return None


def validate_zambian_mobile(raw_phone: str, required: bool = True, expected_network: str = None, label: str = 'Phone number'):
    """
    Validate a Zambian mobile phone number (and optionally enforce a specific carrier).
    Returns (ok: bool, normalized_phone_or_none: str | None, error_message: str | None).
    """
    raw = (raw_phone or '').strip()
    if not raw:
        if required:
            if expected_network:
                prefixes = ' or '.join(ZAMBIAN_NETWORK_PREFIXES[expected_network])
                return False, None, f"Please enter a valid {expected_network} mobile number ({prefixes}..., 10 digits)."
            return False, None, f"{label} is required."
        return True, None, None

    if re.search(r'[^0-9+\s()-]', raw):
        return False, None, f"{label} must contain only digits (and optional +260 prefix)."

    norm = normalize_zambian_phone(raw)
    if len(norm) != 10 or not norm.startswith('0'):
        return False, None, f"{label} must be a valid 10-digit Zambian mobile number (e.g., 097XXXXXXX or +26097XXXXXXX)."

    detected = detect_zambian_network(norm)
    if not detected:
        return False, None, (
            f"{label} '{norm}' does not have a valid Zambian mobile prefix "
            "(allowed: Airtel 097/077, MTN 096/076, Zamtel 095/075)."
        )

    if expected_network:
        expected_prefixes = ' or '.join(ZAMBIAN_NETWORK_PREFIXES[expected_network])
        if detected != expected_network:
            return False, None, (
                f"Only {expected_network} numbers ({expected_prefixes}) are allowed for this payment method. "
                f"The number entered ({norm}) belongs to {detected}, which is not accepted here."
            )

    return True, norm, None


def validate_full_name(raw_name: str, label: str = 'Full Name'):
    """Validate a person's name: letters, spaces, apostrophes, hyphens, periods only (2-100 chars)."""
    name = re.sub(r'\s+', ' ', (raw_name or '').strip())
    if not name:
        return False, '', f"{label} is required."
    if len(name) < 2 or len(name) > 100:
        return False, '', f"{label} must be between 2 and 100 characters."
    if not _NAME_RE.match(name):
        return False, '', f"{label} may only contain letters, spaces, hyphens (-), apostrophes ('), and periods (.)."
    return True, name, None


def validate_username(raw_username: str):
    """Validate username: 3-30 chars, alphanumeric with _, ., - (no spaces)."""
    username = (raw_username or '').strip()
    if not username:
        return False, '', "Username is required."
    if not _USERNAME_RE.match(username):
        return False, '', "Username must be 3-30 characters and contain only letters, numbers, '.', '_', or '-' (starting and ending with a letter or number)."
    return True, username, None


def validate_email(raw_email: str, required: bool = True, label: str = 'Email address'):
    """Validate an email address strictly."""
    email = (raw_email or '').strip().lower()
    if not email:
        if required:
            return False, None, f"{label} is required."
        return True, None, None
    if len(email) > 120 or not _EMAIL_RE.match(email) or '..' in email:
        return False, None, f"Please enter a valid {label.lower()} (e.g., name@example.com)."
    return True, email, None


def validate_password(raw_password: str, required: bool = True, label: str = 'Password'):
    """Validate password length and reject blank-only passwords."""
    pwd = raw_password or ''
    if not pwd:
        if required:
            return False, f"{label} is required."
        return True, None
    if not pwd.strip():
        return False, f"{label} cannot consist only of spaces."
    if len(pwd) < 6:
        return False, f"{label} should not be less than 6 characters. Please create a strong password."
    if len(pwd) > 128:
        return False, f"{label} must be 128 characters or fewer."
    return True, None


def validate_city(raw_city: str, default: str = 'Lusaka'):
    """Validate city name (letters, spaces, hyphens)."""
    city = re.sub(r'\s+', ' ', (raw_city or '').strip())
    if not city:
        return True, default, None
    if len(city) < 2 or len(city) > 60 or not _CITY_RE.match(city):
        return False, '', "City name must contain only letters and spaces (2-60 characters)."
    return True, city, None


def validate_text_field(raw_text: str, label: str, required: bool = False, min_len: int = 0, max_len: int = 300, require_alnum: bool = False):
    """Validate free-text fields such as address, notes, instructions, or service names."""
    text = re.sub(r'\s+', ' ', (raw_text or '').strip())
    if not text:
        if required:
            return False, '', f"{label} is required."
        return True, '', None
    if len(text) < min_len:
        return False, '', f"{label} must be at least {min_len} characters."
    if len(text) > max_len:
        return False, '', f"{label} must be {max_len} characters or fewer."
    if require_alnum and not re.search(r'[A-Za-z0-9]', text):
        return False, '', f"{label} must contain letters or numbers."
    return True, text, None


def validate_number(raw_val, label: str, min_val: float = None, max_val: float = None, allow_zero: bool = True, integer_only: bool = False, default=None):
    """Parse and validate a finite float or integer within bounds."""
    if raw_val is None or str(raw_val).strip() == '':
        if default is not None:
            return True, default, None
        return False, None, f"{label} is required."
    try:
        num = int(str(raw_val).strip()) if integer_only else float(str(raw_val).strip())
    except (ValueError, TypeError):
        kind = "whole number" if integer_only else "valid number"
        return False, None, f"{label} must be a {kind}."

    if not math.isfinite(num):
        return False, None, f"{label} must be a finite number."
    if not allow_zero and num <= 0:
        return False, None, f"{label} must be greater than 0."
    if min_val is not None and num < min_val:
        return False, None, f"{label} must be at least {min_val}."
    if max_val is not None and num > max_val:
        return False, None, f"{label} must not exceed {max_val}."
    return True, num, None


def validate_date_not_past(raw_date: str, label: str = 'Date', required: bool = False):
    """Validate YYYY-MM-DD or ISO datetime string and ensure it is not earlier than today."""
    val = (raw_date or '').strip()
    if not val:
        if required:
            return False, None, f"{label} is required."
        return True, None, None

    parsed_date = None
    for fmt in ('%Y-%m-%d', '%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S'):
        try:
            parsed_date = datetime.strptime(val, fmt).date()
            break
        except ValueError:
            continue

    if parsed_date is None:
        return False, None, f"{label} must be a valid date (YYYY-MM-DD)."
    if parsed_date < date.today():
        return False, None, f"{label} cannot be in the past."
    return True, val, None


def validate_order_number(raw_order_num: str):
    """Validate order tracking number format."""
    val = (raw_order_num or '').strip().upper()
    if not val:
        return False, '', "Please enter an order tracking number."
    if not _ORDER_NUM_RE.match(val):
        return False, '', "Invalid order number format. Use letters, numbers, and hyphens only (e.g., WZ-2026-1001)."
    return True, val, None


def validate_transaction_reference(raw_ref: str, required: bool = False):
    """Validate payment transaction reference characters and length."""
    val = (raw_ref or '').strip()
    if not val:
        if required:
            return False, '', "Transaction reference is required for this payment method."
        return True, '', None
    if not _REFERENCE_RE.match(val):
        return False, '', "Transaction reference must be 3-60 characters (letters, numbers, spaces, '-', '.', '_', ':', '/')."
    return True, val, None
