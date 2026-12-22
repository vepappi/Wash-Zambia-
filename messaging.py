"""Email (SMTP), WhatsApp, and SMS dispatcher for one-time login keys."""
import base64
import json
import os
import smtplib
import ssl
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from email.message import EmailMessage

import models

LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "message_dispatch.log")


def _get_cfg(key: str, env_key: str, settings: dict = None) -> str:
    env_val = os.environ.get(env_key, "").strip()
    if env_val:
        return env_val
    if settings:
        return str(settings.get(key, "") or "").strip()
    return ""


def _append_dispatch_log(tag: str, recipient: str, username: str, message_body: str):
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {tag} | to={recipient} | user=@{username} | {message_body}\n"
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line)


def _smtp_login_clean(server, smtp_user: str, smtp_pass: str):
    """Authenticate cleanly via AUTH PLAIN / LOGIN without masking 535 behind a reconnect drop."""
    server.user, server.password = smtp_user, smtp_pass
    esmtp_features = getattr(server, "esmtp_features", {})
    auth_list = esmtp_features.get("auth", "").split()
    if "PLAIN" in auth_list:
        code, resp = server.auth("PLAIN", server.auth_plain, initial_response_ok=True)
        if code in (235, 503):
            return
        raise smtplib.SMTPAuthenticationError(code, resp)
    server.login(smtp_user, smtp_pass)


def _send_smtp_email(to_email: str, subject: str, plain_body: str, html_body: str, settings: dict = None):
    """Send an email via configured SMTP credentials. Returns None if not configured, else (ok, error)."""
    smtp_host = _get_cfg("smtp_host", "SMTP_HOST", settings) or "smtp.gmail.com"
    smtp_port_raw = _get_cfg("smtp_port", "SMTP_PORT", settings) or "587"
    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        smtp_port = 587

    smtp_user = _get_cfg("smtp_username", "SMTP_USERNAME", settings)
    smtp_pass = "".join(_get_cfg("smtp_password", "SMTP_PASSWORD", settings).split())
    from_name = _get_cfg("smtp_from_name", "SMTP_FROM_NAME", settings) or "Wash Zambia Laundry"

    if not smtp_user or not smtp_pass:
        return None

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{smtp_user}>"
    msg["To"] = to_email
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        context = ssl.create_default_context()
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, context=context, timeout=15) as server:
                server.ehlo()
                _smtp_login_clean(server, smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                _smtp_login_clean(server, smtp_user, smtp_pass)
                server.send_message(msg)
        return True, None
    except smtplib.SMTPAuthenticationError as exc:
        err_text = exc.smtp_error.decode("utf-8", errors="replace") if isinstance(exc.smtp_error, bytes) else str(exc.smtp_error)
        return False, (
            f"Gmail rejected Sender Email ({smtp_user}) or App Password (HTTP/SMTP {exc.smtp_code}: {err_text.splitlines()[0]}). "
            "Check that Sender Email is your real Gmail address and Google App Password is the 16-letter App Password from Google Account -> Security -> 2-Step Verification -> App passwords (NOT your normal Gmail password)."
        )
    except Exception as exc:
        return False, str(exc)


def _send_brevo_email(to_email: str, subject: str, plain_body: str, html_body: str, settings: dict = None):
    """Send an email via Brevo Transactional Email HTTPS API. Returns None if unconfigured, else (ok, error)."""
    api_key = _get_cfg("brevo_api_key", "BREVO_API_KEY", settings)
    sender_email = _get_cfg("brevo_sender_email", "BREVO_SENDER_EMAIL", settings)
    from_name = _get_cfg("smtp_from_name", "SMTP_FROM_NAME", settings) or "Wash Zambia Laundry"

    if not api_key or not sender_email:
        return None

    if api_key.startswith("xsmtpsib-"):
        return False, (
            "You pasted a Brevo SMTP Key (starts with xsmtpsib-), not a Brevo API Key. "
            "On Brevo, click the 'API Keys' tab right next to 'SMTP' (app.brevo.com/settings/keys/api), "
            "click 'Generate a new API key', and paste the key starting with xkeysib-."
        )

    payload = json.dumps({
        "sender": {"name": from_name, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": plain_body,
        "htmlContent": html_body,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
            "User-Agent": "WashZambiaLaundry/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            resp.read()
        return True, None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        detail = body
        try:
            parsed = json.loads(body)
            detail = parsed.get("message") or parsed.get("code") or body
        except ValueError:
            pass
        return False, f"Brevo API error (HTTP {exc.code}): {detail}"
    except (urllib.error.URLError, OSError) as exc:
        return False, f"Network error reaching Brevo API: {exc}"


def _dispatch_email(to_email: str, subject: str, plain_body: str, html_body: str, settings: dict = None):
    """Route email delivery via the selected provider (Brevo API or SMTP). Returns (provider, ok_or_none, error)."""
    provider_pref = _get_cfg("email_provider", "EMAIL_PROVIDER", settings).lower()
    has_brevo = bool(_get_cfg("brevo_api_key", "BREVO_API_KEY", settings))

    if provider_pref == "brevo" or (not provider_pref and has_brevo):
        res = _send_brevo_email(to_email, subject, plain_body, html_body, settings=settings)
        if res is None:
            return (
                "brevo_unconfigured",
                None,
                "Brevo API Key and Verified Sender Email are not saved yet. "
                "Sign in at /admin/login -> Settings -> Live Email Delivery, enter your Brevo Verified Sender Email "
                "and Brevo API Key, and click Save Business Settings.",
            )
        ok, err = res
        return "brevo_api", ok, err

    res = _send_smtp_email(to_email, subject, plain_body, html_body, settings=settings)
    if res is None:
        return (
            "smtp_unconfigured",
            None,
            "Email delivery credentials are not saved yet. "
            "Sign in at /admin/login -> Settings -> Live Email Delivery to set up Brevo API (recommended) or Gmail / SMTP.",
        )
    ok, err = res
    return "smtp_email", ok, err


def _send_otp_email(
    to_email: str,
    code: str,
    username: str,
    full_name: str,
    subject: str,
    heading: str,
    intro_text: str,
    plain_line: str,
    log_label: str,
    settings: dict = None,
    testing: bool = False,
) -> dict:
    """Shared email OTP / login-key formatter and dispatcher for recovery & registration."""
    recipient = (to_email or "").strip()
    display_name = full_name or username
    plain_body = (
        f"Hello {display_name},\n\n"
        f"{plain_line}\n"
        f"This code expires in 10 minutes. Do not share this code with anyone.\n\n"
        f"Wash Zambia Laundry & Dry Cleaning • Rhodespark, Lusaka"
    )
    html_body = (
        f"<div style=\"font-family:Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;background:#f8fafc;border-radius:16px;border:1px solid #e2e8f0;\">"
        f"<div style=\"text-align:center;margin-bottom:20px;\">"
        f"<span style=\"display:inline-block;padding:6px 14px;border-radius:999px;background:#1d4ed8;color:#ffffff;font-weight:bold;font-size:12px;\">WASH ZAMBIA LAUNDRY</span>"
        f"</div>"
        f"<h2 style=\"color:#0f172a;margin:0 0 8px 0;\">{heading}</h2>"
        f"<p style=\"color:#475569;font-size:14px;line-height:1.5;\">Hello <strong>{display_name}</strong>, {intro_text} (<strong>@{username}</strong>):</p>"
        f"<div style=\"margin:20px 0;padding:16px;background:#eff6ff;border:2px solid #2563eb;border-radius:12px;text-align:center;\">"
        f"<span style=\"font-family:monospace;font-size:28px;font-weight:900;letter-spacing:3px;color:#db2777;\">{code}</span>"
        f"</div>"
        f"<p style=\"color:#64748b;font-size:12px;\">This code expires in 10 minutes and can only be used once. Do not share it with anyone.</p>"
        f"<hr style=\"border:none;border-top:1px solid #e2e8f0;margin:18px 0;\">"
        f"<p style=\"color:#94a3b8;font-size:11px;margin:0;\">Plot 104, Rhodespark, Lusaka &bull; Wash Zambia Computerised Laundry System</p>"
        f"</div>"
    )

    print(f"[Wash Zambia Email] Preparing {log_label} email to {recipient} for @{username}")

    if not testing:
        provider, ok, err = _dispatch_email(recipient, subject, plain_body, html_body, settings=settings)
        if ok is None:
            _append_dispatch_log(
                f"[Wash Zambia {log_label} NOT SENT - UNCONFIGURED]",
                recipient,
                username,
                plain_body.replace("\n", " "),
            )
            return {
                "sent": False,
                "live": False,
                "provider": provider,
                "to": recipient,
                "channel": "email",
                "error": err,
            }

        tag = (
            f"[Wash Zambia Live {log_label} SENT ({provider})]"
            if ok
            else f"[Wash Zambia Live {log_label} FAILED ({provider})]"
        )
        _append_dispatch_log(tag, recipient, username, err or "Delivered live")
        return {
            "sent": ok,
            "live": True,
            "provider": provider,
            "to": recipient,
            "channel": "email",
            "error": err,
        }

    _append_dispatch_log(f"[Wash Zambia {log_label} TEST MODE]", recipient, username, plain_body.replace("\n", " "))
    return {
        "sent": True,
        "live": False,
        "provider": "local_dispatch",
        "to": recipient,
        "channel": "email",
        "error": None,
    }


def send_email_login_key(
    to_email: str,
    login_key: str,
    username: str,
    full_name: str = "",
    settings: dict = None,
    testing: bool = False,
) -> dict:
    """Dispatch a one-time login key privately via Email (Brevo API or SMTP)."""
    return _send_otp_email(
        to_email=to_email,
        code=login_key,
        username=username,
        full_name=full_name,
        subject="Wash Zambia - Your One-Time Login Key",
        heading="Account Recovery Login Key",
        intro_text="use the one-time login key below to recover your account",
        plain_line=f"Wash Zambia Account Recovery: Your one-time login key for @{username} is {login_key}.",
        log_label="Email",
        settings=settings,
        testing=testing,
    )


def send_registration_otp(
    to_email: str,
    otp_code: str,
    username: str,
    full_name: str = "",
    settings: dict = None,
    testing: bool = False,
) -> dict:
    """Dispatch a new-customer registration verification OTP via Email (Brevo API or SMTP)."""
    return _send_otp_email(
        to_email=to_email,
        code=otp_code,
        username=username,
        full_name=full_name,
        subject="Wash Zambia - Verify Your New Account (OTP Code)",
        heading="Verify Your Wash Zambia Account",
        intro_text="enter the verification OTP below to activate your new customer account",
        plain_line=f"Wash Zambia Account Verification: Your new-account OTP for @{username} is {otp_code}.",
        log_label="Registration OTP",
        settings=settings,
        testing=testing,
    )


def send_test_email(to_email: str, settings: dict = None) -> dict:
    """Send a live test email via the active email provider (Brevo API or SMTP)."""
    recipient = (to_email or "").strip()
    if not recipient or "@" not in recipient:
        return {"sent": False, "error": "Please enter a valid recipient email address."}

    subject = "Wash Zambia - Live Email Configuration Test"
    plain_body = (
        "Success! Your Wash Zambia live email settings are working properly and ready to deliver one-time login keys."
    )
    html_body = (
        "<div style=\"font-family:Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;background:#f8fafc;border-radius:16px;border:1px solid #e2e8f0;\">"
        "<h2 style=\"color:#1d4ed8;margin-top:0;\">Wash Zambia Live Email Working</h2>"
        "<p style=\"color:#334155;font-size:14px;\">Your email delivery settings are configured properly and ready to send live password-recovery login keys.</p>"
        "</div>"
    )
    provider, ok, err = _dispatch_email(recipient, subject, plain_body, html_body, settings=settings)
    if ok is None:
        return {"sent": False, "provider": provider, "error": err}
    return {"sent": ok, "provider": provider, "error": err}


def _post_twilio(account_sid: str, auth_token: str, from_num: str, to_num: str, body: str):
    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    data = urllib.parse.urlencode({"From": from_num, "To": to_num, "Body": body}).encode("utf-8")
    creds = base64.b64encode(f"{account_sid}:{auth_token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Basic {creds}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def _post_whatsapp_cloud(token: str, phone_number_id: str, to_number: str, body: str):
    url = f"https://graph.facebook.com/v20.0/{phone_number_id}/messages"
    payload = json.dumps({
        "messaging_product": "whatsapp",
        "to": to_number.lstrip("+"),
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def _post_africastalking(username: str, api_key: str, to_number: str, body: str, sender_id: str = ""):
    base_url = (
        "https://api.sandbox.africastalking.com/version1/messaging"
        if username.lower() == "sandbox"
        else "https://api.africastalking.com/version1/messaging"
    )
    form = {"username": username, "to": to_number, "message": body}
    if sender_id:
        form["from"] = sender_id
    data = urllib.parse.urlencode(form).encode("utf-8")
    req = urllib.request.Request(
        base_url,
        data=data,
        headers={
            "apiKey": api_key,
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def send_login_key(phone: str, login_key: str, channel: str, username: str, settings: dict = None, testing: bool = False) -> dict:
    """Dispatch a one-time login key privately via WhatsApp or Direct Message (SMS)."""
    norm_channel = "whatsapp" if (channel or "").strip().lower() == "whatsapp" else "sms"
    to_number = models.format_e164_zambia(phone) or (phone or "").strip()
    message_body = (
        f"Wash Zambia Account Recovery: Your one-time login key for @{username} is "
        f"{login_key}. It expires in 10 minutes. Do not share this code."
    )

    tag = "[Wash Zambia WhatsApp]" if norm_channel == "whatsapp" else "[Wash Zambia Direct SMS]"
    print(f"{tag} Login key sent to {to_number} for @{username}: {login_key}")
    _append_dispatch_log(tag, to_number, username, message_body)

    if not testing:
        if norm_channel == "whatsapp":
            wa_token = _get_cfg("whatsapp_api_token", "WHATSAPP_API_TOKEN", settings)
            wa_phone_id = _get_cfg("whatsapp_phone_number_id", "WHATSAPP_PHONE_NUMBER_ID", settings)
            tw_sid = _get_cfg("twilio_account_sid", "TWILIO_ACCOUNT_SID", settings)
            tw_token = _get_cfg("twilio_auth_token", "TWILIO_AUTH_TOKEN", settings)
            tw_wa_from = _get_cfg("twilio_whatsapp_from", "TWILIO_WHATSAPP_FROM", settings)

            if wa_token and wa_phone_id:
                try:
                    _post_whatsapp_cloud(wa_token, wa_phone_id, to_number, message_body)
                    return {"sent": True, "live": True, "provider": "meta_whatsapp", "to": to_number, "channel": norm_channel, "error": None}
                except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                    return {"sent": False, "live": True, "provider": "meta_whatsapp", "to": to_number, "channel": norm_channel, "error": str(exc)}

            if tw_sid and tw_token and tw_wa_from:
                from_val = tw_wa_from if tw_wa_from.startswith("whatsapp:") else f"whatsapp:{tw_wa_from}"
                to_val = f"whatsapp:{to_number}"
                try:
                    _post_twilio(tw_sid, tw_token, from_val, to_val, message_body)
                    return {"sent": True, "live": True, "provider": "twilio_whatsapp", "to": to_number, "channel": norm_channel, "error": None}
                except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                    return {"sent": False, "live": True, "provider": "twilio_whatsapp", "to": to_number, "channel": norm_channel, "error": str(exc)}

        else:
            tw_sid = _get_cfg("twilio_account_sid", "TWILIO_ACCOUNT_SID", settings)
            tw_token = _get_cfg("twilio_auth_token", "TWILIO_AUTH_TOKEN", settings)
            tw_sms_from = _get_cfg("twilio_sms_from", "TWILIO_SMS_FROM", settings)
            at_user = _get_cfg("at_username", "AT_USERNAME", settings)
            at_key = _get_cfg("at_api_key", "AT_API_KEY", settings)
            at_sender = _get_cfg("at_sender_id", "AT_SENDER_ID", settings)

            if tw_sid and tw_token and tw_sms_from:
                try:
                    _post_twilio(tw_sid, tw_token, tw_sms_from, to_number, message_body)
                    return {"sent": True, "live": True, "provider": "twilio_sms", "to": to_number, "channel": norm_channel, "error": None}
                except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                    return {"sent": False, "live": True, "provider": "twilio_sms", "to": to_number, "channel": norm_channel, "error": str(exc)}

            if at_user and at_key:
                try:
                    _post_africastalking(at_user, at_key, to_number, message_body, at_sender)
                    return {"sent": True, "live": True, "provider": "africastalking_sms", "to": to_number, "channel": norm_channel, "error": None}
                except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
                    return {"sent": False, "live": True, "provider": "africastalking_sms", "to": to_number, "channel": norm_channel, "error": str(exc)}

    return {"sent": True, "live": False, "provider": "local_dispatch", "to": to_number, "channel": norm_channel, "error": None}
