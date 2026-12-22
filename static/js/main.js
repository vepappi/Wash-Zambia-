/* Wash Zambia - Shared Client-Side Helpers & Strict Input Validation */

function togglePasswordVisibility(btn) {
    if (!btn) return;
    const container = btn.parentElement;
    const input = container ? container.querySelector('input[type="password"], input[type="text"]') : null;
    if (!input) return;
    const icon = btn.querySelector('i');
    if (input.type === 'password') {
        input.type = 'text';
        btn.setAttribute('aria-label', 'Hide password');
        btn.setAttribute('title', 'Hide password');
        if (icon) {
            icon.classList.remove('fa-eye');
            icon.classList.add('fa-eye-slash');
        }
    } else {
        input.type = 'password';
        btn.setAttribute('aria-label', 'Show password');
        btn.setAttribute('title', 'Show password');
        if (icon) {
            icon.classList.remove('fa-eye-slash');
            icon.classList.add('fa-eye');
        }
    }
}

const WashValidators = (function () {
    const NETWORK_PREFIXES = {
        Airtel: ['097', '077'],
        MTN: ['096', '076'],
        Zamtel: ['095', '075'],
    };

    const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,24}$/;
    const USERNAME_RE = /^[A-Za-z0-9](?:[A-Za-z0-9_.-]{1,28}[A-Za-z0-9])$/;
    const NAME_RE = /^[A-Za-z][A-Za-z\s'.-]{1,99}$/;
    const CITY_RE = /^[A-Za-z][A-Za-z\s'.-]{1,59}$/;
    const ORDER_NUM_RE = /^[A-Z0-9-]{3,30}$/;
    const REF_RE = /^[A-Za-z0-9._:/ -]{3,60}$/;

    function normalizeZambianPhone(raw) {
        const val = (raw || '').trim();
        if (!val) return '';
        if (/[^0-9+\s()-]/.test(val)) return '';
        const digits = val.replace(/\D/g, '');
        if (digits.startsWith('260') && digits.length === 12) {
            return '0' + digits.slice(3);
        }
        if (digits.length === 9 && (digits[0] === '9' || digits[0] === '7')) {
            return '0' + digits;
        }
        return digits;
    }

    function detectZambianNetwork(norm) {
        if (!/^\d{10}$/.test(norm)) return null;
        const prefix = norm.slice(0, 3);
        for (const [net, prefixes] of Object.entries(NETWORK_PREFIXES)) {
            if (prefixes.includes(prefix)) return net;
        }
        return null;
    }

    function validateZambianPhone(raw, { required = true, expectedNetwork = null, label = 'Phone number' } = {}) {
        const val = (raw || '').trim();
        if (!val) {
            if (required) {
                if (expectedNetwork) {
                    const p = NETWORK_PREFIXES[expectedNetwork].join(' or ');
                    return { ok: false, normalized: '', error: `Please enter a valid ${expectedNetwork} mobile number (${p}..., 10 digits).` };
                }
                return { ok: false, normalized: '', error: `${label} is required.` };
            }
            return { ok: true, normalized: '', error: '' };
        }
        if (/[^0-9+\s()-]/.test(val)) {
            return { ok: false, normalized: '', error: `${label} must contain only digits (and optional +260 prefix).` };
        }
        const norm = normalizeZambianPhone(val);
        if (norm.length !== 10 || !norm.startsWith('0')) {
            return { ok: false, normalized: '', error: `${label} must be a valid 10-digit Zambian mobile number (e.g., 097XXXXXXX or +26097XXXXXXX).` };
        }
        const detected = detectZambianNetwork(norm);
        if (!detected) {
            return {
                ok: false,
                normalized: '',
                error: `${label} '${norm}' is not a valid Zambian prefix (Airtel 097/077, MTN 096/076, Zamtel 095/075).`
            };
        }
        if (expectedNetwork && detected !== expectedNetwork) {
            const p = NETWORK_PREFIXES[expectedNetwork].join(' or ');
            return {
                ok: false,
                normalized: norm,
                error: `Only ${expectedNetwork} numbers (${p}) are allowed here. ${norm} is a ${detected} number and is rejected.`
            };
        }
        return { ok: true, normalized: norm, error: '' };
    }

    function validateByRule(el) {
        const rule = el.getAttribute('data-wz-validate');
        if (!rule) return { ok: true, error: '' };

        // Skip validation for hidden/disabled inputs unless explicitly opted-in
        if (el.disabled) return { ok: true, error: '' };
        if (el.offsetParent === null && el.type !== 'hidden') return { ok: true, error: '' };

        const raw = (el.value || '').trim();
        const isRequired = el.hasAttribute('required') || el.getAttribute('data-wz-required') === 'true';
        const label = el.getAttribute('data-wz-label') || 'This field';

        if (!raw) {
            if (isRequired) return { ok: false, error: `${label} is required.` };
            return { ok: true, error: '' };
        }

        switch (rule) {
            case 'name': {
                const clean = raw.replace(/\s+/g, ' ');
                if (clean.length < 2 || clean.length > 100 || !NAME_RE.test(clean)) {
                    return { ok: false, error: `${label} must be 2-100 characters using letters, spaces, hyphens (-), apostrophes ('), or periods (.).` };
                }
                return { ok: true, error: '' };
            }
            case 'username': {
                if (!USERNAME_RE.test(raw)) {
                    return { ok: false, error: 'Username must be 3-30 chars (letters, numbers, ., _, - only, no spaces).' };
                }
                return { ok: true, error: '' };
            }
            case 'email': {
                if (raw.length > 120 || raw.includes('..') || !EMAIL_RE.test(raw)) {
                    return { ok: false, error: `Please enter a valid ${label.toLowerCase()} (e.g., name@example.com).` };
                }
                return { ok: true, error: '' };
            }
            case 'password': {
                if (!raw) return { ok: false, error: `${label} cannot be only spaces.` };
                if ((el.value || '').length < 6) return { ok: false, error: `${label} should not be less than 6 characters. Please create a strong password.` };
                if ((el.value || '').length > 128) return { ok: false, error: `${label} must be 128 characters or fewer.` };
                return { ok: true, error: '' };
            }
            case 'phone': {
                return validateZambianPhone(raw, { required: isRequired, label });
            }
            case 'phone-list': {
                const parts = raw.replace(/,/g, '/').split('/').map(s => s.trim()).filter(Boolean);
                if (!parts.length) return isRequired ? { ok: false, error: `${label} is required.` } : { ok: true, error: '' };
                for (const p of parts) {
                    const res = validateZambianPhone(p, { required: true, label });
                    if (!res.ok) return res;
                }
                return { ok: true, error: '' };
            }
            case 'mtn-phone': {
                return validateZambianPhone(raw, { required: isRequired, expectedNetwork: 'MTN', label });
            }
            case 'airtel-phone': {
                return validateZambianPhone(raw, { required: isRequired, expectedNetwork: 'Airtel', label });
            }
            case 'zamtel-phone': {
                return validateZambianPhone(raw, { required: isRequired, expectedNetwork: 'Zamtel', label });
            }
            case 'city': {
                const clean = raw.replace(/\s+/g, ' ');
                if (clean.length < 2 || clean.length > 60 || !CITY_RE.test(clean)) {
                    return { ok: false, error: 'City must contain only letters and spaces (2-60 chars).' };
                }
                return { ok: true, error: '' };
            }
            case 'address': {
                const minLen = parseInt(el.getAttribute('data-wz-minlen') || '3', 10);
                const clean = raw.replace(/\s+/g, ' ');
                if (clean.length < minLen || clean.length > 250 || !/[A-Za-z0-9]/.test(clean)) {
                    return { ok: false, error: `${label} must be ${minLen}-250 characters and contain letters or numbers.` };
                }
                return { ok: true, error: '' };
            }
            case 'order-number': {
                if (!ORDER_NUM_RE.test(raw.toUpperCase())) {
                    return { ok: false, error: 'Order number may only contain letters, numbers, and hyphens (e.g., WZ-2026-1001).' };
                }
                return { ok: true, error: '' };
            }
            case 'otp': {
                let cleaned = raw.toUpperCase();
                if (cleaned.startsWith('WZ')) cleaned = cleaned.slice(2);
                cleaned = cleaned.replace(/[-\s]/g, '');
                if (!/^\d{6}$/.test(cleaned)) {
                    return { ok: false, error: 'Code must be 6 digits (e.g., WZ-123456).' };
                }
                return { ok: true, error: '' };
            }
            case 'reference': {
                if (!REF_RE.test(raw)) {
                    return { ok: false, error: 'Reference must be 3-60 valid characters (letters, numbers, spaces, -, ., _, :, /).' };
                }
                return { ok: true, error: '' };
            }
            case 'positive-number':
            case 'non-negative-number': {
                const num = Number(raw);
                const allowZero = (rule === 'non-negative-number');
                const minAttr = el.hasAttribute('min') ? Number(el.getAttribute('min')) : (allowZero ? 0 : 0.01);
                const maxAttr = el.hasAttribute('max') ? Number(el.getAttribute('max')) : null;
                if (!Number.isFinite(num)) {
                    return { ok: false, error: `${label} must be a valid number.` };
                }
                if (!allowZero && num <= 0) {
                    return { ok: false, error: `${label} must be greater than 0.` };
                }
                if (num < minAttr) {
                    return { ok: false, error: `${label} must be at least ${minAttr}.` };
                }
                if (maxAttr !== null && Number.isFinite(maxAttr) && num > maxAttr) {
                    return { ok: false, error: `${label} cannot exceed ${maxAttr}.` };
                }
                return { ok: true, error: '' };
            }
            case 'port': {
                const port = Number(raw);
                if (!Number.isInteger(port) || port < 1 || port > 65535) {
                    return { ok: false, error: 'SMTP port must be a whole number between 1 and 65535.' };
                }
                return { ok: true, error: '' };
            }
            default:
                return { ok: true, error: '' };
        }
    }

    function showFieldError(el, msg) {
        const wrapper = el.closest('div.relative') ? el.closest('div.relative').parentElement : el.parentElement;
        if (!wrapper) return;
        let errNode = wrapper.querySelector(':scope > .wz-field-error');
        if (msg) {
            el.classList.add('border-rose-500', 'ring-2', 'ring-rose-200');
            if (!errNode) {
                errNode = document.createElement('p');
                errNode.className = 'wz-field-error text-[11px] font-semibold text-rose-600 mt-1';
                wrapper.appendChild(errNode);
            }
            errNode.textContent = msg;
        } else {
            el.classList.remove('border-rose-500', 'ring-2', 'ring-rose-200');
            if (errNode) errNode.remove();
        }
    }

    function attachAll() {
        document.querySelectorAll('form').forEach(form => {
            const fields = form.querySelectorAll('[data-wz-validate]');
            if (!fields.length) return;

            fields.forEach(el => {
                const handler = () => {
                    const res = validateByRule(el);
                    el.setCustomValidity(res.ok ? '' : res.error);
                    showFieldError(el, res.ok ? '' : res.error);
                };
                el.addEventListener('input', handler);
                el.addEventListener('blur', handler);
            });

            form.addEventListener('submit', e => {
                // Allow resend buttons or non-verify actions to bypass OTP field check
                const submitter = e.submitter;
                if (submitter && submitter.formaction) return;
                const actionInput = form.querySelector('input[name="action"]');
                if (actionInput && actionInput.value === 'resend') return;

                let firstInvalid = null;
                form.querySelectorAll('[data-wz-validate]').forEach(el => {
                    const res = validateByRule(el);
                    el.setCustomValidity(res.ok ? '' : res.error);
                    showFieldError(el, res.ok ? '' : res.error);
                    if (!res.ok && !firstInvalid) {
                        firstInvalid = el;
                    }
                });

                if (firstInvalid) {
                    e.preventDefault();
                    firstInvalid.focus();
                }
            });
        });
    }

    document.addEventListener('DOMContentLoaded', attachAll);

    return {
        NETWORK_PREFIXES,
        normalizeZambianPhone,
        detectZambianNetwork,
        validateZambianPhone,
        validateByRule,
        showFieldError,
    };
})();
