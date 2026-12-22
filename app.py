import os
import io
import csv
import math
import secrets
import time
from datetime import datetime, timedelta
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for, 
    flash, session, jsonify, Response, abort
)

import models
import database
import messaging
import validators
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

app.secret_key = os.environ.get('FLASK_SECRET_KEY')

if not app.secret_key:
    raise RuntimeError("FLASK_SECRET_KEY is not configured.")
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
database.init_db()

# Jinja template filter for Zambian Kwacha formatting
@app.template_filter('currency')
def currency_filter(val):
    try:
        val = float(val)
        return f"K{val:,.2f}"
    except (ValueError, TypeError):
        return f"K{val}"

@app.template_filter('status_badge')
def status_badge_filter(status):
    badges = {
        'Pending': 'bg-pink-100 text-pink-700 border-pink-300 font-bold',
        'In Washing': 'bg-blue-100 text-blue-700 border-blue-300 font-bold',
        'Drying': 'bg-blue-50 text-blue-600 border-blue-200 font-bold',
        'Ironing & Pressing': 'bg-pink-50 text-pink-600 border-pink-200 font-bold',
        'Ready for Collection': 'bg-pink-100 text-pink-800 border-pink-300 font-extrabold',
        'Out for Delivery': 'bg-blue-100 text-blue-800 border-blue-300 font-bold',
        'Completed': 'bg-blue-600 text-white border-blue-700 font-bold shadow-xs',
        'Cancelled': 'bg-pink-100 text-pink-800 border-pink-300 font-bold',
    }
    return badges.get(status, 'bg-slate-100 text-slate-800 border-slate-300')

@app.template_filter('payment_badge')
def payment_badge_filter(status):
    badges = {
        'Paid': 'bg-blue-600 text-white border-blue-700 font-bold shadow-xs',
        'Partially Paid': 'bg-pink-100 text-pink-700 border-pink-300 font-bold',
        'Unpaid': 'bg-pink-50 text-pink-600 border-pink-200 font-bold',
        'Refunded': 'bg-slate-100 text-slate-700 border-slate-300',
    }
    return badges.get(status, 'bg-slate-100 text-slate-800 border-slate-300')

@app.context_processor
def inject_common():
    settings = models.get_settings()
    pending_orders_count = 0
    active_orders_count = 0
    user = session.get('user')
    if user:
        db_user = models.get_user_by_id(user.get('id'))
        if db_user:
            user['full_name'] = db_user['full_name']
            user['username'] = db_user['username']
            user['email'] = db_user['email']
            session['user'] = user
    if user and user.get('role') in ['admin', 'staff']:
        conn = database.get_db_connection()
        pending_orders_count = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'Pending'").fetchone()[0]
        active_orders_count = conn.execute("SELECT COUNT(*) FROM orders WHERE status NOT IN ('Completed', 'Cancelled')").fetchone()[0]
        conn.close()
    return {
        'settings': settings,
        'current_user': user,
        'pending_orders_count': pending_orders_count,
        'active_orders_count': active_orders_count,
        'now': datetime.now()
    }

RESEND_COOLDOWN_SECONDS = 10

def _safe_next_url(next_url):
    if next_url and isinstance(next_url, str) and next_url.startswith('/') and not next_url.startswith('//'):
        return next_url
    return None

# ==========================================
# AUTH DECORATORS
# ==========================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash("Please sign in or create a customer account to place orders or access customer services.", "warning")
            next_target = request.full_path.rstrip('?') if request.query_string else request.path
            return redirect(url_for('login', next=next_target))
        return f(*args, **kwargs)
    return decorated_function

def staff_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash("Please sign in through the Admin / Staff Portal first.", "warning")
            return redirect(url_for('admin_login', next=request.path))
        if session['user']['role'] not in ('admin', 'staff'):
            flash("Access denied. Staff or Administrator privileges required.", "danger")
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash("Please sign in through the Admin / Staff Portal first.", "warning")
            return redirect(url_for('admin_login', next=request.path))
        if session['user']['role'] != 'admin':
            flash("Access denied. Administrator privileges required.", "danger")
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

# ==========================================
# PUBLIC ROUTES
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/services-pricing')
def public_services_pricing():
    services = models.get_services(active_only=True)
    categories = {}
    for svc in services:
        cat = svc['category']
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(svc)
    return render_template('public_services.html', categories=categories, services=services)

@app.route('/opaque-packaging')
def opaque_packaging():
    return render_template('opaque_packaging.html')

@app.route('/track', methods=['GET', 'POST'])
@login_required
def track():
    order_number = request.args.get('order_number') or request.form.get('order_number')
    order = None
    items = []
    logs = []
    payments = []

    if order_number is not None and order_number.strip():
        ok, clean_order_num, err = validators.validate_order_number(order_number)
        if not ok:
            flash(err, "warning")
            return render_template('track.html', order=None, items=[], logs=[], payments=[], order_number=order_number.strip())
        order_number = clean_order_num
        order = models.get_order_by_number(order_number)
        if order:
            user = session['user']
            if user.get('role') == 'customer' and order['customer_id'] != user.get('customer_id'):
                flash("You can only track orders belonging to your account.", "danger")
                order = None
            else:
                items = models.get_order_items(order['id'])
                logs = models.get_order_tracking_logs(order['id'])
                payments = models.get_order_payments(order['id'])
        else:
            flash(f"Order #{order_number} not found. Please verify your tracking number.", "warning")
    elif request.method == 'POST':
        flash("Please enter an order tracking number.", "warning")

    return render_template('track.html', order=order, items=items, logs=logs, payments=payments, order_number=order_number)

def _login_user_session(user):
    session['user'] = {
        'id': user['id'],
        'username': user['username'],
        'full_name': user['full_name'],
        'email': user['email'],
        'role': user['role']
    }
    if user['role'] == 'customer':
        cust = models.get_customer_by_user_id(user['id'])
        if not cust:
            cust_id, code = models.create_customer(
                user['full_name'],
                user['phone'] or '',
                user['email'],
                notes='Linked automatically on login',
                user_id=user['id']
            )
            session['user']['customer_id'] = cust_id
            session['user']['customer_code'] = code
        else:
            session['user']['customer_id'] = cust['id']
            session['user']['customer_code'] = cust['customer_code']
    session.modified = True

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash("Please enter both your username (or email) and password.", "warning")
            return render_template('login.html')
        if len(username) > 120 or len(password) > 128:
            flash("Invalid credentials length.", "danger")
            return render_template('login.html')
        user = models.authenticate_user(username, password)
        if user:
            if user['role'] in ('admin', 'staff'):
                flash("Administrator and staff accounts must sign in through the dedicated Admin / Staff Portal (/admin/login).", "warning")
                return render_template('login.html')
            _login_user_session(user)
            flash(f"Welcome back, {user['full_name']}!", "success")
            next_url = _safe_next_url(request.args.get('next'))
            return redirect(next_url or url_for('dashboard'))
        else:
            flash("Invalid username or password. Please try again.", "danger")

    return render_template('login.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    current = session.get('user')
    if current and current.get('role') in ('admin', 'staff'):
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash("Please enter both your administrator/staff username and password.", "warning")
            return render_template('admin_login.html')
        if len(username) > 120 or len(password) > 128:
            flash("Invalid credentials length.", "danger")
            return render_template('admin_login.html')
        user = models.authenticate_user(username, password)
        if user:
            if user['role'] not in ('admin', 'staff'):
                flash("Access restricted. Customer accounts must sign in via the Customer Login page.", "danger")
                return render_template('admin_login.html')
            _login_user_session(user)
            flash(f"Welcome back, {user['full_name']} ({user['role'].title()} Portal)!", "success")
            next_url = _safe_next_url(request.args.get('next'))
            return redirect(next_url or url_for('dashboard'))
        else:
            flash("Invalid administrator or staff credentials. Please try again.", "danger")

    return render_template('admin_login.html')

def _dispatch_recovery_key(user_id: int, username: str, target_email: str, full_name: str = ""):
    """Create a one-time login key and dispatch it privately via Email."""
    _, login_key, expires_at = models.create_login_key(user_id, target_email, channel='email')
    dispatch = messaging.send_email_login_key(
        target_email,
        login_key,
        username,
        full_name=full_name,
        settings=models.get_settings(),
        testing=app.config.get('TESTING', False),
    )
    return dispatch, expires_at

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email_raw = request.form.get('email', '').strip()
        selected_user_id = request.form.get('user_id', '').strip()

        ok_email, email, err_email = validators.validate_email(email_raw, required=True)
        if not ok_email:
            flash(err_email, "warning")
            return render_template('forgot_password.html', email=email_raw)

        if selected_user_id and not selected_user_id.isdigit():
            flash("Invalid account selection.", "warning")
            return render_template('forgot_password.html', email=email)

        matches = models.find_users_by_email(email)
        if not matches:
            flash("No account was found with that email address. Please check the email and try again.", "danger")
            return render_template('forgot_password.html', email=email)

        if len(matches) == 1:
            user = matches[0]
        elif selected_user_id.isdigit():
            user = next((u for u in matches if str(u['id']) == selected_user_id), None)
            if not user:
                flash("Please select one of the accounts linked to this email address.", "warning")
                return render_template('forgot_password.html', email=email, matched_accounts=matches)
        else:
            return render_template('forgot_password.html', email=email, matched_accounts=matches)

        target_email = (user['email'] or email).strip()
        dispatch, expires_at = _dispatch_recovery_key(
            user['id'], user['username'], target_email, full_name=user['full_name']
        )
        if not dispatch['sent']:
            err_detail = dispatch.get('error') or "Unable to send the login key email right now. Please check your Email / SMTP settings or try again."
            flash(f"Email could not be sent: {err_detail}", "danger")
            return render_template('forgot_password.html', email=email)

        session['account_recovery'] = {
            'user_id': user['id'],
            'username': user['username'],
            'full_name': user['full_name'],
            'email_raw': target_email,
            'email_masked': models.mask_email(target_email),
            'delivery_channel': 'email',
            'channel_label': 'Email',
            'expires_at': expires_at.strftime('%H:%M'),
            'sent_at': time.time(),
        }
        flash(f"A one-time login key has been sent via Email to {session['account_recovery']['email_masked']}.", "success")
        return redirect(url_for('verify_login_key'))

    return render_template('forgot_password.html')

@app.route('/forgot-password/verify', methods=['GET', 'POST'])
def verify_login_key():
    recovery = session.get('account_recovery')
    if not recovery:
        flash("Please enter your email address first to receive a login key.", "warning")
        return redirect(url_for('forgot_password'))

    elapsed = time.time() - float(recovery.get('sent_at', 0))
    resend_wait = max(0, int(math.ceil(RESEND_COOLDOWN_SECONDS - elapsed)))

    if request.method == 'POST':
        action = request.form.get('action', 'verify')
        if action == 'resend':
            if resend_wait > 0:
                flash(f"Please wait {resend_wait} second{'s' if resend_wait != 1 else ''} before requesting another login key.", "warning")
                return redirect(url_for('verify_login_key'))

            dispatch, expires_at = _dispatch_recovery_key(
                recovery['user_id'],
                recovery['username'],
                recovery['email_raw'],
                full_name=recovery.get('full_name', ''),
            )
            if not dispatch['sent']:
                err_detail = dispatch.get('error') or "Unable to send the login key email right now. Please check your Email / SMTP settings or try again."
                flash(f"Email could not be sent: {err_detail}", "danger")
                return redirect(url_for('verify_login_key'))

            recovery['delivery_channel'] = 'email'
            recovery['channel_label'] = 'Email'
            recovery['expires_at'] = expires_at.strftime('%H:%M')
            recovery['sent_at'] = time.time()
            session['account_recovery'] = recovery
            session.modified = True
            flash(f"A new login key has been sent via Email to {recovery['email_masked']}.", "info")
            return redirect(url_for('verify_login_key'))

        login_key = request.form.get('login_key', '').strip()
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        cleaned_login_key = models.clean_otp_digits(login_key)
        if len(cleaned_login_key) != 6 or not cleaned_login_key.isdigit():
            flash("Login key must be a 6-digit code (e.g., WZ-123456).", "warning")
            return render_template('verify_login_key.html', recovery=recovery, resend_wait=resend_wait)

        if new_password or confirm_password:
            ok_pwd, err_pwd = validators.validate_password(new_password, required=True, label='New password')
            if not ok_pwd:
                flash(err_pwd, "warning")
                return render_template('verify_login_key.html', recovery=recovery, resend_wait=resend_wait)
            if new_password != confirm_password:
                flash("New password and confirmation do not match.", "danger")
                return render_template('verify_login_key.html', recovery=recovery, resend_wait=resend_wait)

        ok, msg = models.verify_login_key(recovery['user_id'], login_key)
        if not ok:
            flash(msg, "danger")
            return render_template('verify_login_key.html', recovery=recovery, resend_wait=resend_wait)

        user = models.get_user_by_id(recovery['user_id'])
        if not user:
            session.pop('account_recovery', None)
            flash("Account could not be found. Please try again.", "danger")
            return redirect(url_for('forgot_password'))

        if new_password:
            models.update_user_password(user['id'], new_password)

        session.pop('account_recovery', None)
        _login_user_session(user)

        if new_password:
            flash("Account recovered! Your new password has been saved and you are now signed in.", "success")
        else:
            flash(f"Account recovered! Welcome back, {user['full_name']}.", "success")
        return redirect(url_for('dashboard'))

    return render_template('verify_login_key.html', recovery=recovery, resend_wait=resend_wait)

@app.route('/quick-login/<role>')
def quick_login(role):
    if not app.config.get('TESTING'):
        flash("Direct 1-click demo access is disabled. Please sign in with your personal credentials.", "warning")
        return redirect(url_for('login'))
    credentials = {
        'admin': ('admin', 'admin123'),
        'staff': ('staff', 'staff123'),
        'customer': ('customer', 'customer123')
    }
    if role in credentials:
        username, pwd = credentials[role]
        user = models.authenticate_user(username, pwd)
        if not user:
            conn = database.get_db_connection()
            user = conn.execute("SELECT * FROM users WHERE role = ? ORDER BY id ASC LIMIT 1", (role,)).fetchone()
            conn.close()
        if user:
            _login_user_session(user)
            flash(f"Logged in as {user['full_name']} ({role.upper()})", "success")
            return redirect(url_for('dashboard'))
    flash("Quick login failed.", "danger")
    return redirect(url_for('login'))

def _dispatch_registration_otp(email: str, username: str, full_name: str):
    """Generate a 6-digit registration OTP, send via email, and return (dispatch, otp_hash, expires_ts, expires_str)."""
    digits = f"{secrets.randbelow(1000000):06d}"
    otp_code = f"WZ-{digits}"
    otp_hash = database.hash_password(digits)
    expires_dt = datetime.now() + timedelta(minutes=10)
    expires_ts = time.time() + 600
    dispatch = messaging.send_registration_otp(
        email,
        otp_code,
        username,
        full_name=full_name,
        settings=models.get_settings(),
        testing=app.config.get('TESTING', False),
    )
    return dispatch, otp_hash, expires_ts, expires_dt.strftime('%H:%M')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        raw_full_name = request.form.get('full_name', '').strip()
        raw_phone = request.form.get('phone', '').strip()
        raw_email = request.form.get('email', '').strip().lower()
        raw_username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        raw_address = request.form.get('address', '').strip()
        raw_city = request.form.get('city', 'Lusaka').strip() or 'Lusaka'

        form_data = {
            'full_name': raw_full_name,
            'phone': raw_phone,
            'email': raw_email,
            'username': raw_username,
            'address': raw_address,
            'city': raw_city,
        }

        ok_name, full_name, err = validators.validate_full_name(raw_full_name)
        if not ok_name:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_phone, phone, err = validators.validate_zambian_mobile(raw_phone, required=True, label='Phone number')
        if not ok_phone:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_email, email, err = validators.validate_email(raw_email, required=True)
        if not ok_email:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_user, username, err = validators.validate_username(raw_username)
        if not ok_user:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_pwd, err = validators.validate_password(password, required=True)
        if not ok_pwd:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_city, city, err = validators.validate_city(raw_city, default='Lusaka')
        if not ok_city:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok_addr, address, err = validators.validate_text_field(
            raw_address, 'Residential address', required=False, min_len=3, max_len=250, require_alnum=True
        )
        if not ok_addr:
            flash(err, "warning")
            return render_template('register.html', form_data=form_data)

        ok, err = models.check_user_availability(username, email)
        if not ok:
            flash(err, "danger")
            return render_template('register.html', form_data=form_data)

        dispatch, otp_hash, expires_ts, expires_str = _dispatch_registration_otp(email, username, full_name)
        if not dispatch['sent']:
            err_detail = dispatch.get('error') or "Unable to send verification OTP email right now."
            flash(f"Verification OTP could not be sent: {err_detail}", "danger")
            return render_template('register.html', form_data=form_data)

        session['pending_registration'] = {
            'full_name': full_name,
            'phone': phone,
            'email': email,
            'email_masked': models.mask_email(email),
            'username': username,
            'password_hash': database.hash_password(password),
            'address': address,
            'city': city,
            'next_url': _safe_next_url(request.args.get('next')),
            'otp_hash': otp_hash,
            'expires_at_ts': expires_ts,
            'expires_at': expires_str,
            'attempts': 0,
            'sent_at': time.time(),
        }
        flash(f"An OTP has been sent to your email ({session['pending_registration']['email_masked']}). Check your email and enter the code number.", "success")
        return redirect(url_for('verify_registration_otp'))

    return render_template('register.html')


@app.route('/register/verify-otp', methods=['GET', 'POST'])
def verify_registration_otp():
    pending = session.get('pending_registration')
    if not pending:
        flash("Please fill in your registration details first to receive a verification OTP.", "warning")
        return redirect(url_for('register'))

    elapsed = time.time() - float(pending.get('sent_at', 0))
    resend_wait = max(0, int(math.ceil(RESEND_COOLDOWN_SECONDS - elapsed)))

    if request.method == 'POST':
        action = request.form.get('action', 'verify')
        if action == 'resend':
            if resend_wait > 0:
                flash(f"Please wait {resend_wait} second{'s' if resend_wait != 1 else ''} before requesting another OTP.", "warning")
                return redirect(url_for('verify_registration_otp'))

            dispatch, otp_hash, expires_ts, expires_str = _dispatch_registration_otp(
                pending['email'], pending['username'], pending['full_name']
            )
            if not dispatch['sent']:
                err_detail = dispatch.get('error') or "Unable to resend verification OTP right now."
                flash(f"Verification OTP could not be sent: {err_detail}", "danger")
                return redirect(url_for('verify_registration_otp'))

            pending['otp_hash'] = otp_hash
            pending['expires_at_ts'] = expires_ts
            pending['expires_at'] = expires_str
            pending['attempts'] = 0
            pending['sent_at'] = time.time()
            session['pending_registration'] = pending
            session.modified = True
            flash(f"A new verification OTP has been sent to {pending['email_masked']}.", "info")
            return redirect(url_for('verify_registration_otp'))

        if time.time() > float(pending.get('expires_at_ts', 0)):
            flash("Your verification OTP has expired. Click 'Resend Verification OTP' to get a fresh code.", "danger")
            return render_template('verify_registration_otp.html', pending=pending, resend_wait=0)

        if int(pending.get('attempts', 0)) >= 5:
            session.pop('pending_registration', None)
            flash("Too many incorrect OTP attempts. Please submit your registration again.", "danger")
            return redirect(url_for('register'))

        cleaned_otp = models.clean_otp_digits(request.form.get('otp_code', ''))
        if len(cleaned_otp) != 6 or not cleaned_otp.isdigit():
            flash("Verification OTP must be a 6-digit code (e.g., WZ-123456).", "warning")
            return render_template('verify_registration_otp.html', pending=pending, resend_wait=resend_wait)
        if database.hash_password(cleaned_otp) != pending['otp_hash']:
            pending['attempts'] = int(pending.get('attempts', 0)) + 1
            session['pending_registration'] = pending
            session.modified = True
            if pending['attempts'] >= 5:
                session.pop('pending_registration', None)
                flash("Too many incorrect OTP attempts. Please register again.", "danger")
                return redirect(url_for('register'))
            flash("Invalid verification OTP. Please check your email and try again.", "danger")
            return render_template('verify_registration_otp.html', pending=pending, resend_wait=resend_wait)

        user_id, err = models.create_user(
            pending['username'],
            pending['password_hash'],
            pending['full_name'],
            pending['email'],
            pending['phone'],
            role='customer',
            is_prehashed=True,
        )
        if err:
            session.pop('pending_registration', None)
            flash(err, "danger")
            return redirect(url_for('register'))

        _, code = models.create_customer(
            pending['full_name'],
            pending['phone'],
            pending['email'],
            pending.get('address', ''),
            pending.get('city', 'Lusaka'),
            notes='Registered & verified via email OTP',
            user_id=user_id,
        )

        next_url = pending.get('next_url')
        session.pop('pending_registration', None)

        user = models.get_user_by_id(user_id)
        if user:
            _login_user_session(user)

        flash(f"Email verified & account created! Your customer ID is {code}.", "success")
        return redirect(next_url or url_for('dashboard'))

    return render_template('verify_registration_otp.html', pending=pending, resend_wait=resend_wait)

@app.route('/logout')
def logout():
    was_staff_or_admin = session.get('user', {}).get('role') in ('admin', 'staff')
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for('admin_login') if was_staff_or_admin else url_for('index'))

# ==========================================
# DASHBOARD
# ==========================================
@app.route('/dashboard')
@login_required
def dashboard():
    user = session['user']
    if user['role'] == 'customer':
        cust_id = user.get('customer_id')
        if not cust_id:
            cust = models.get_customer_by_user_id(user['id'])
            if cust:
                cust_id = cust['id']
                session['user']['customer_id'] = cust_id

        orders = models.get_orders(customer_id=cust_id) if cust_id else []
        active_orders = [o for o in orders if o['status'] not in ('Completed', 'Cancelled')]
        completed_orders = [o for o in orders if o['status'] == 'Completed']
        total_spent = sum(o['paid_amount'] for o in orders)
        outstanding = sum(o['total_amount'] - o['paid_amount'] for o in orders if o['payment_status'] != 'Paid')

        return render_template('dashboard.html', 
                               user_role='customer',
                               orders=orders,
                               active_orders=active_orders,
                               completed_orders=completed_orders,
                               total_spent=total_spent,
                               outstanding=outstanding)
    else:
        stats = models.get_dashboard_stats()
        return render_template('dashboard.html', user_role=user['role'], stats=stats)

# ==========================================
# CUSTOMERS MANAGEMENT
# ==========================================
def _validate_customer_form(form):
    """Validate customer create/edit form fields. Returns (ok, cleaned_dict, error_msg)."""
    ok_name, full_name, err = validators.validate_full_name(form.get('full_name', ''), label='Customer Name')
    if not ok_name:
        return False, None, err

    ok_phone, phone, err = validators.validate_zambian_mobile(form.get('phone', ''), required=True, label='Phone number')
    if not ok_phone:
        return False, None, err

    ok_email, email, err = validators.validate_email(form.get('email', ''), required=False)
    if not ok_email:
        return False, None, err

    ok_city, city, err = validators.validate_city(form.get('city', 'Lusaka'), default='Lusaka')
    if not ok_city:
        return False, None, err

    ok_addr, address, err = validators.validate_text_field(
        form.get('address', ''), 'Address', required=False, min_len=3, max_len=250, require_alnum=True
    )
    if not ok_addr:
        return False, None, err

    ok_notes, notes, err = validators.validate_text_field(
        form.get('notes', ''), 'Notes', required=False, max_len=500
    )
    if not ok_notes:
        return False, None, err

    return True, {
        'full_name': full_name,
        'phone': phone,
        'email': email,
        'address': address,
        'city': city,
        'notes': notes,
    }, None

@app.route('/customers')
@staff_required
def customers_list():
    query = request.args.get('q', '').strip()
    customers = models.get_customers(query if query else None)
    return render_template('customers/index.html', customers=customers, search_query=query)

@app.route('/customers/new', methods=['GET', 'POST'])
@staff_required
def customer_create():
    if request.method == 'POST':
        ok, data, err = _validate_customer_form(request.form)
        if not ok:
            flash(err, "warning")
            return render_template('customers/create.html', form_data=request.form)

        cust_id, code = models.create_customer(
            data['full_name'], data['phone'], data['email'],
            data['address'], data['city'], data['notes']
        )
        flash(f"Customer {data['full_name']} ({code}) created successfully!", "success")
        return redirect(url_for('customer_view', customer_id=cust_id))

    return render_template('customers/create.html')

@app.route('/customers/<int:customer_id>')
@staff_required
def customer_view(customer_id):
    customer = models.get_customer_by_id(customer_id)
    if not customer:
        flash("Customer not found.", "warning")
        return redirect(url_for('customers_list'))

    orders = models.get_orders(customer_id=customer_id)
    total_spent = sum(o['paid_amount'] for o in orders)
    balance_due = sum(o['total_amount'] - o['paid_amount'] for o in orders if o['payment_status'] != 'Paid')

    return render_template('customers/view.html', customer=customer, orders=orders, total_spent=total_spent, balance_due=balance_due)

@app.route('/customers/<int:customer_id>/edit', methods=['GET', 'POST'])
@staff_required
def customer_edit(customer_id):
    customer = models.get_customer_by_id(customer_id)
    if not customer:
        flash("Customer not found.", "warning")
        return redirect(url_for('customers_list'))

    if request.method == 'POST':
        ok, data, err = _validate_customer_form(request.form)
        if not ok:
            flash(err, "warning")
            return render_template('customers/edit.html', customer=customer)

        full_name = data['full_name']
        phone = data['phone']
        email = data['email']
        address = data['address']
        city = data['city']
        notes = data['notes']

        models.update_customer(customer_id, full_name, phone, email, address, city, notes)
        if customer['user_id']:
            linked_user = models.get_user_by_id(customer['user_id'])
            if linked_user:
                ok, sync_err = models.update_user_credentials(
                    user_id=linked_user['id'],
                    username=linked_user['username'],
                    full_name=full_name,
                    email=email,
                    phone=phone,
                )
                if not ok:
                    models.update_user_credentials(
                        user_id=linked_user['id'],
                        username=linked_user['username'],
                        full_name=full_name,
                        email=linked_user['email'],
                        phone=phone,
                    )
                    flash(f"Customer profile updated, though login email could not be synced ({sync_err}).", "warning")
                    return redirect(url_for('customer_view', customer_id=customer_id))
        flash("Customer profile updated successfully.", "success")
        return redirect(url_for('customer_view', customer_id=customer_id))

    return render_template('customers/edit.html', customer=customer)

@app.route('/customers/<int:customer_id>/delete', methods=['POST'])
@staff_required
def customer_delete(customer_id):
    force = (request.form.get('force') == '1' or request.args.get('force') == '1')
    success, msg = models.delete_customer(customer_id, force=force)
    if success:
        flash(msg, "success")
        return redirect(url_for('customers_list'))
    else:
        flash(msg, "danger")
        return redirect(request.referrer or url_for('customer_view', customer_id=customer_id))

# ==========================================
# ORDERS MANAGEMENT
# ==========================================
@app.route('/orders')
@login_required
def orders_list():
    user = session['user']
    status_filter = request.args.get('status', 'All')
    payment_filter = request.args.get('payment', 'All')
    search_query = request.args.get('q', '').strip()

    if user['role'] == 'customer':
        cust_id = user.get('customer_id')
        orders = models.get_orders(status_filter=status_filter, payment_filter=payment_filter, search_query=search_query, customer_id=cust_id)
    else:
        orders = models.get_orders(status_filter=status_filter, payment_filter=payment_filter, search_query=search_query)

    return render_template('orders/index.html', orders=orders, 
                           current_status=status_filter, 
                           current_payment=payment_filter, 
                           search_query=search_query)

@app.route('/orders/new', methods=['GET', 'POST'])
@staff_required
def order_create():
    services = models.get_services(active_only=True)
    customers = models.get_customers()

    if request.method == 'POST':
        raw_customer_id = (request.form.get('customer_id') or '').strip()
        new_customer_name = request.form.get('new_customer_name', '').strip()
        new_customer_phone = request.form.get('new_customer_phone', '').strip()
        new_customer_address = request.form.get('new_customer_address', '').strip()

        customer_id = None
        inline_customer_payload = None
        if raw_customer_id:
            if not raw_customer_id.isdigit() or not models.get_customer_by_id(int(raw_customer_id)):
                flash("Selected customer does not exist.", "danger")
                return render_template('orders/create.html', services=services, customers=customers)
            customer_id = int(raw_customer_id)
        elif new_customer_name or new_customer_phone:
            ok_name, clean_cust_name, err = validators.validate_full_name(new_customer_name, label='New Customer Name')
            if not ok_name:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)
            ok_phone, clean_cust_phone, err = validators.validate_zambian_mobile(new_customer_phone, required=True, label='New Customer Phone')
            if not ok_phone:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)
            ok_caddr, clean_cust_addr, err = validators.validate_text_field(
                new_customer_address, 'New Customer Address', required=False, min_len=3, max_len=250, require_alnum=True
            )
            if not ok_caddr:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)
            inline_customer_payload = (clean_cust_name, clean_cust_phone, clean_cust_addr)
        else:
            flash("Please select an existing customer or enter a new customer's details.", "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        service_type = (request.form.get('service_type') or 'Standard').strip()
        if service_type not in validators.ALLOWED_SERVICE_TYPES:
            flash("Invalid service speed selected.", "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        delivery_type = (request.form.get('delivery_type') or 'Walk-in').strip()
        if delivery_type not in validators.ALLOWED_DELIVERY_TYPES:
            flash("Invalid delivery option selected.", "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_daddr, delivery_address, err = validators.validate_text_field(
            request.form.get('delivery_address', ''),
            'Delivery address',
            required=(delivery_type == 'Pickup & Delivery'),
            min_len=3,
            max_len=250,
            require_alnum=True,
        )
        if not ok_daddr:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_due, due_date, err = validators.validate_date_not_past(
            request.form.get('due_date', ''), label='Due date', required=False
        )
        if not ok_due:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_exp, express_fee, err = validators.validate_number(
            request.form.get('express_fee'), 'Express fee', min_val=0.0, max_val=100000.0, allow_zero=True, default=0.0
        )
        if not ok_exp:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_del, delivery_fee, err = validators.validate_number(
            request.form.get('delivery_fee'), 'Delivery fee', min_val=0.0, max_val=100000.0, allow_zero=True, default=0.0
        )
        if not ok_del:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_disc, discount, err = validators.validate_number(
            request.form.get('discount'), 'Discount', min_val=0.0, max_val=100000.0, allow_zero=True, default=0.0
        )
        if not ok_disc:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        ok_inst, special_instructions, err = validators.validate_text_field(
            request.form.get('special_instructions', ''), 'Special instructions', required=False, max_len=500
        )
        if not ok_inst:
            flash(err, "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        # Process item rows
        service_ids = request.form.getlist('service_id[]')
        quantities = request.form.getlist('quantity[]')
        unit_prices = request.form.getlist('unit_price[]')
        item_names = request.form.getlist('item_name[]')
        item_notes = request.form.getlist('item_notes[]')

        items = []
        active_services_map = {s['id']: s for s in services}
        for i in range(len(service_ids)):
            raw_sid = (service_ids[i] or '').strip()
            raw_qty = (quantities[i] if i < len(quantities) else '').strip()
            if not raw_sid and not raw_qty:
                continue
            if not raw_sid.isdigit() or int(raw_sid) not in active_services_map:
                flash(f"Row {i + 1}: Please select a valid active laundry service.", "warning")
                return render_template('orders/create.html', services=services, customers=customers)

            svc = active_services_map[int(raw_sid)]
            is_kg = (svc['unit_type'] == 'kg')
            ok_qty, qty_val, err = validators.validate_number(
                raw_qty, f"Row {i + 1} quantity",
                min_val=0.1 if is_kg else 1, max_val=1000.0, allow_zero=False, integer_only=not is_kg
            )
            if not ok_qty:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)

            raw_price = (unit_prices[i] if i < len(unit_prices) else '').strip()
            ok_price, price_val, err = validators.validate_number(
                raw_price, f"Row {i + 1} unit price",
                min_val=0.01, max_val=100000.0, allow_zero=False, default=float(svc['price_zmw'])
            )
            if not ok_price:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)

            raw_iname = (item_names[i] if i < len(item_names) else '').strip() or svc['name']
            ok_iname, clean_iname, err = validators.validate_text_field(
                raw_iname, f"Row {i + 1} item name", required=True, min_len=2, max_len=120, require_alnum=True
            )
            if not ok_iname:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)

            raw_inote = (item_notes[i] if i < len(item_notes) else '').strip()
            ok_inote, clean_inote, err = validators.validate_text_field(
                raw_inote, f"Row {i + 1} notes", required=False, max_len=250
            )
            if not ok_inote:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)

            items.append({
                'service_id': svc['id'],
                'item_name': clean_iname,
                'quantity': float(qty_val),
                'unit_price': float(price_val),
                'item_notes': clean_inote
            })

        if not items:
            flash("Please add at least one laundry item to the order.", "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        subtotal = sum(it['unit_price'] * it['quantity'] for it in items)
        gross_total = subtotal + float(express_fee) + float(delivery_fee)
        if float(discount) > gross_total + 0.01:
            flash(f"Discount (K{discount:,.2f}) cannot exceed the order total (K{gross_total:,.2f}).", "warning")
            return render_template('orders/create.html', services=services, customers=customers)

        total_amount = max(0.0, gross_total - float(discount))
        raw_initial_pay = (request.form.get('initial_payment') or '').strip()
        initial_pay_val = 0.0
        init_pay_method = (request.form.get('payment_method') or 'Cash').strip()
        init_pay_ref = ''
        if raw_initial_pay:
            ok_ip, initial_pay_val, err = validators.validate_number(
                raw_initial_pay, 'Initial payment', min_val=0.0, max_val=round(total_amount, 2) + 0.01, allow_zero=True
            )
            if not ok_ip:
                flash(err, "warning")
                return render_template('orders/create.html', services=services, customers=customers)
            if initial_pay_val > 0:
                if init_pay_method not in validators.ALLOWED_STAFF_PAYMENT_METHODS:
                    flash("Invalid initial payment method selected.", "warning")
                    return render_template('orders/create.html', services=services, customers=customers)
                ok_ref, init_pay_ref, err = validators.validate_transaction_reference(
                    request.form.get('payment_reference', ''), required=False
                )
                if not ok_ref:
                    flash(err, "warning")
                    return render_template('orders/create.html', services=services, customers=customers)

        if inline_customer_payload:
            customer_id, _ = models.create_customer(
                inline_customer_payload[0], inline_customer_payload[1], address=inline_customer_payload[2]
            )

        staff_id = session['user']['id']
        order_id, order_number = models.create_order(
            customer_id=customer_id,
            staff_id=staff_id,
            items=items,
            service_type=service_type,
            delivery_type=delivery_type,
            delivery_address=delivery_address,
            due_date=due_date,
            express_fee=express_fee,
            delivery_fee=delivery_fee,
            discount=discount,
            special_instructions=special_instructions
        )

        # Check if an initial deposit was made right away
        if initial_pay_val > 0:
            models.record_payment(
                order_id=order_id,
                amount_zmw=min(float(initial_pay_val), total_amount),
                payment_method=init_pay_method,
                transaction_reference=init_pay_ref,
                payment_notes='Payment collected upon order drop-off',
                recorded_by=staff_id
            )

        flash(f"Order #{order_number} created successfully!", "success")
        return redirect(url_for('order_view', order_id=order_id))

    prefill_customer_id = request.args.get('customer_id')
    return render_template('orders/create.html', services=services, customers=customers, prefill_customer_id=prefill_customer_id)

@app.route('/orders/<int:order_id>')
@login_required
def order_view(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(url_for('orders_list'))

    # Security check for customers
    user = session['user']
    if user['role'] == 'customer':
        cust_id = user.get('customer_id')
        if order['customer_id'] != cust_id:
            flash("You do not have permission to view this order.", "danger")
            return redirect(url_for('dashboard'))

    items = models.get_order_items(order_id)
    tracking_logs = models.get_order_tracking_logs(order_id)
    payments = models.get_order_payments(order_id)

    stages = ['Pending', 'In Washing', 'Drying', 'Ironing & Pressing', 'Ready for Collection', 'Completed']

    return render_template('orders/view.html', order=order, items=items, 
                           tracking_logs=tracking_logs, payments=payments,
                           stages=stages)

@app.route('/orders/<int:order_id>/status', methods=['POST'])
@staff_required
def order_update_status(order_id):
    new_status = (request.form.get('new_status') or '').strip()
    raw_note = request.form.get('change_note', '')
    staff_id = session['user']['id']

    if new_status not in validators.ALLOWED_ORDER_STATUSES:
        flash("Invalid order status selected.", "danger")
        return redirect(url_for('order_view', order_id=order_id))

    ok_note, change_note, err = validators.validate_text_field(raw_note, 'Status change note', required=False, max_len=300)
    if not ok_note:
        flash(err, "warning")
        return redirect(url_for('order_view', order_id=order_id))

    if models.update_order_status(order_id, new_status, changed_by=staff_id, change_note=change_note):
        flash(f"Order status updated to '{new_status}'.", "success")
    else:
        flash("Order not found.", "warning")

    return redirect(url_for('order_view', order_id=order_id))

@app.route('/orders/<int:order_id>/invoice')
@login_required
def order_invoice(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(url_for('track'))

    # Security check: if customer user is logged in, ensure they own this order
    user = session.get('user')
    if user and user.get('role') == 'customer':
        if order['customer_id'] != user.get('customer_id'):
            flash("You do not have permission to view this invoice.", "danger")
            return redirect(url_for('dashboard'))

    items = models.get_order_items(order_id)
    payments = models.get_order_payments(order_id)
    return render_template('orders/invoice.html', order=order, items=items, payments=payments)

@app.route('/orders/<int:order_id>/download-receipt')
@login_required
def order_download_receipt(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(url_for('track'))

    user = session.get('user')
    if user and user.get('role') == 'customer':
        if order['customer_id'] != user.get('customer_id'):
            flash("You do not have permission to download this receipt.", "danger")
            return redirect(url_for('dashboard'))

    items = models.get_order_items(order_id)
    payments = models.get_order_payments(order_id)

    if float(order['paid_amount'] or 0) <= 0 or not payments:
        flash(f"No receipt can be generated for Order #{order['order_number']} because no payment amount has been entered yet.", "warning")
        if user and user.get('role') == 'customer':
            return redirect(url_for('order_pay', order_id=order_id))
        return redirect(url_for('order_view', order_id=order_id))

    settings = models.get_settings()

    receipt_html = render_template('orders/receipt_download.html',
                                   order=order,
                                   items=items,
                                   payments=payments,
                                   settings=settings,
                                   now=datetime.now())

    response = Response(receipt_html, mimetype='text/html')
    filename = f"WashZambia_Receipt_{order['order_number']}.html"
    response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response

@app.route('/orders/<int:order_id>/pay', methods=['GET', 'POST'])
@login_required
def order_pay(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(url_for('track'))

    user = session.get('user')
    if user and user.get('role') == 'customer':
        if order['customer_id'] != user.get('customer_id'):
            flash("You do not have permission to pay for this order.", "danger")
            return redirect(url_for('dashboard'))

    if order['balance_due'] <= 0:
        flash(f"Order #{order['order_number']} is already paid in full!", "info")
        return redirect(url_for('order_invoice', order_id=order_id))

    if request.method == 'POST':
        amount_str = request.form.get('amount_zmw', '').strip()
        payment_method = (request.form.get('payment_method') or '').strip()
        phone_number = request.form.get('phone_number', '').strip()

        # Card online payment is currently In Progress
        if payment_method == 'Card' or 'card' in payment_method.lower():
            flash("Card online payment is currently In Progress. Please use MTN Mobile Money, Airtel Money, or Zamtel Kwacha.", "warning")
            return redirect(url_for('order_pay', order_id=order_id))

        if payment_method not in validators.PAYMENT_METHOD_NETWORK:
            flash("Invalid payment method selected. Please choose MTN Mobile Money, Airtel Money, or Zamtel Kwacha.", "danger")
            return redirect(url_for('order_pay', order_id=order_id))

        expected_network = validators.PAYMENT_METHOD_NETWORK[payment_method]
        ok_phone, normalized_phone, phone_err = validators.validate_zambian_mobile(
            phone_number,
            required=True,
            expected_network=expected_network,
            label=f"{payment_method} number",
        )
        if not ok_phone:
            flash(phone_err, "danger")
            return redirect(url_for('order_pay', order_id=order_id))

        balance_due = float(order['balance_due'])
        ok_amt, amount_zmw, amt_err = validators.validate_number(
            amount_str,
            'Payment amount',
            min_val=0.01,
            max_val=round(balance_due, 2) + 0.01,
            allow_zero=False,
        )
        if not ok_amt:
            if "must not exceed" in (amt_err or ""):
                flash(f"Payment amount cannot exceed the remaining balance of K{balance_due:,.2f}.", "warning")
            else:
                flash(amt_err, "danger")
            return redirect(url_for('order_pay', order_id=order_id))

        if amount_zmw > balance_due:
            amount_zmw = balance_due

        # Generate realistic Zambian reference
        rand_digits = 100000 + secrets.randbelow(900000)
        if payment_method == 'MTN Mobile Money':
            tx_ref = f"MTN-MOMO-{rand_digits}"
            payer_note = f"Paid via MTN MoMo ({normalized_phone})"
        elif payment_method == 'Airtel Money':
            tx_ref = f"AIRTEL-{rand_digits}"
            payer_note = f"Paid via Airtel Money ({normalized_phone})"
        else:
            tx_ref = f"ZAMTEL-{rand_digits}"
            payer_note = f"Paid via Zamtel Kwacha ({normalized_phone})"

        staff_id = user['id'] if (user and user.get('role') in ['admin', 'staff']) else None

        receipt_num, err = models.record_payment(
            order_id=order_id,
            amount_zmw=amount_zmw,
            payment_method=payment_method,
            transaction_reference=tx_ref,
            payment_notes=f"Online client payment: {payer_note}",
            recorded_by=staff_id
        )

        if err:
            flash(f"Payment failed: {err}", "danger")
            return redirect(url_for('order_pay', order_id=order_id))

        # Add tracking log
        models.add_order_tracking_log(
            order_id=order_id,
            note=f"Online payment of K{amount_zmw:,.2f} received via {payment_method} (Ref: {tx_ref}). Receipt {receipt_num} issued.",
            changed_by=staff_id
        )

        flash(f"Payment of K{amount_zmw:,.2f} via {payment_method} successful! Official receipt {receipt_num} generated.", "success")
        return redirect(url_for('order_invoice', order_id=order_id))

    items = models.get_order_items(order_id)
    payments = models.get_order_payments(order_id)
    return render_template(
        'orders/pay.html',
        order=order,
        items=items,
        payments=payments,
        card_status='In Progress',
        network_prefixes=validators.ZAMBIAN_NETWORK_PREFIXES,
    )

@app.route('/orders/<int:order_id>/tags')
@staff_required
def order_tags(order_id):
    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(url_for('orders_list'))
    items = models.get_order_items(order_id)
    return render_template('orders/tags.html', order=order, items=items)

# ==========================================
# PAYMENTS MANAGEMENT
# ==========================================
@app.route('/payments')
@staff_required
def payments_list():
    payments = models.get_all_payments(limit=100)
    stats = models.get_dashboard_stats()
    return render_template('payments/index.html', payments=payments, stats=stats)

@app.route('/payments/record', methods=['POST'])
@staff_required
def payment_record():
    raw_order_id = (request.form.get('order_id') or '').strip()
    raw_amount = request.form.get('amount_zmw', '')
    payment_method = (request.form.get('payment_method') or '').strip()
    raw_ref = request.form.get('transaction_reference', '')
    raw_notes = request.form.get('payment_notes', '')
    staff_id = session['user']['id']

    if not raw_order_id.isdigit():
        flash("Invalid order selected for payment.", "danger")
        return redirect(request.referrer or url_for('payments_list'))
    order_id = int(raw_order_id)

    order = models.get_order_by_id(order_id)
    if not order:
        flash("Order not found.", "warning")
        return redirect(request.referrer or url_for('payments_list'))

    balance_due = float(order['balance_due'])
    if balance_due <= 0:
        flash(f"Order #{order['order_number']} is already paid in full.", "info")
        return redirect(url_for('order_view', order_id=order_id))

    if payment_method not in validators.ALLOWED_STAFF_PAYMENT_METHODS:
        flash("Invalid payment method selected.", "danger")
        return redirect(url_for('order_view', order_id=order_id))

    ok_amt, amount_zmw, err = validators.validate_number(
        raw_amount, 'Payment amount', min_val=0.01, max_val=round(balance_due, 2) + 0.01, allow_zero=False
    )
    if not ok_amt:
        if "must not exceed" in (err or ""):
            flash(f"Payment amount cannot exceed the remaining balance of K{balance_due:,.2f}.", "warning")
        else:
            flash(err, "warning")
        return redirect(url_for('order_view', order_id=order_id))

    if amount_zmw > balance_due:
        amount_zmw = balance_due

    ok_ref, transaction_reference, err = validators.validate_transaction_reference(
        raw_ref, required=(payment_method != 'Cash')
    )
    if not ok_ref:
        flash(err, "warning")
        return redirect(url_for('order_view', order_id=order_id))

    ok_notes, payment_notes, err = validators.validate_text_field(
        raw_notes, 'Payment notes', required=False, max_len=300
    )
    if not ok_notes:
        flash(err, "warning")
        return redirect(url_for('order_view', order_id=order_id))

    receipt_num, err = models.record_payment(
        order_id=order_id,
        amount_zmw=amount_zmw,
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        payment_notes=payment_notes,
        recorded_by=staff_id
    )

    if err:
        flash(err, "danger")
    else:
        flash(f"Payment of K{amount_zmw:,.2f} recorded! Receipt: {receipt_num}", "success")

    return redirect(url_for('order_view', order_id=order_id))

# ==========================================
# CUSTOMER ONLINE LAUNDRY REQUEST
# ==========================================
@app.route('/request-service', methods=['GET', 'POST'])
@login_required
def request_service():
    services = models.get_services(active_only=True)
    user = session['user']
    customer_profile = models.get_customer_by_id(user['customer_id']) if user.get('customer_id') else None

    if request.method == 'POST':
        raw_full_name = request.form.get('full_name', '').strip()
        raw_phone = request.form.get('phone', '').strip()
        raw_email = request.form.get('email', '').strip()
        raw_address = request.form.get('address', '').strip()
        raw_pickup_date = request.form.get('pickup_date', '').strip()
        raw_instructions = request.form.get('instructions', '').strip()
        selected_service_ids = request.form.getlist('service_ids[]')

        ok_name, full_name, err = validators.validate_full_name(raw_full_name)
        if not ok_name:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        ok_phone, phone, err = validators.validate_zambian_mobile(raw_phone, required=True, label='Phone number')
        if not ok_phone:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        ok_email, email, err = validators.validate_email(raw_email, required=False)
        if not ok_email:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        ok_addr, address, err = validators.validate_text_field(
            raw_address, 'Pickup & Delivery Address', required=True, min_len=5, max_len=250, require_alnum=True
        )
        if not ok_addr:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        ok_date, pickup_date, err = validators.validate_date_not_past(raw_pickup_date, label='Pickup date', required=False)
        if not ok_date:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        ok_inst, instructions, err = validators.validate_text_field(
            raw_instructions, 'Special instructions', required=False, max_len=500
        )
        if not ok_inst:
            flash(err, "warning")
            return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)

        # Prepare items before touching customer table
        items = []
        active_services_map = {s['id']: s for s in services}
        if selected_service_ids:
            for s_id in selected_service_ids:
                s_id_clean = (s_id or '').strip()
                if not s_id_clean.isdigit() or int(s_id_clean) not in active_services_map:
                    flash("One or more selected services are invalid or inactive.", "warning")
                    return render_template('request_service.html', services=services, customer_profile=customer_profile, form_data=request.form)
                svc = active_services_map[int(s_id_clean)]
                items.append({
                    'service_id': svc['id'],
                    'item_name': svc['name'],
                    'quantity': 1.0,
                    'unit_price': svc['price_zmw'],
                    'item_notes': 'Online request estimate'
                })
        else:
            # Default laundry item
            first_svc = services[0] if services else None
            if first_svc:
                items.append({
                    'service_id': first_svc['id'],
                    'item_name': first_svc['name'],
                    'quantity': 1.0,
                    'unit_price': first_svc['price_zmw'],
                    'item_notes': 'Pending physical count on pickup'
                })

        if user.get('role') == 'customer' and user.get('customer_id'):
            cust_id = user['customer_id']
        else:
            conn = database.get_db_connection()
            existing = conn.execute("SELECT id FROM customers WHERE phone = ?", (phone,)).fetchone()
            conn.close()

            if existing:
                cust_id = existing['id']
            else:
                cust_id, _ = models.create_customer(full_name, phone, email, address, notes='Booked via online service request')

        order_id, order_number = models.create_order(
            customer_id=cust_id,
            staff_id=None,
            items=items,
            service_type='Standard',
            delivery_type='Pickup & Delivery',
            delivery_address=address,
            due_date=pickup_date,
            delivery_fee=25.0, # Standard Lusaka pickup/delivery
            special_instructions=f"ONLINE REQUEST: {instructions}"
        )

        flash(f"Thank you, {full_name}! Your laundry service request #{order_number} has been placed. Our team will contact you at {phone}.", "success")
        return redirect(url_for('track', order_number=order_number))

    return render_template('request_service.html', services=services, customer_profile=customer_profile)

# ==========================================
# SERVICES & CATALOG (ADMIN)
# ==========================================
@app.route('/services', methods=['GET', 'POST'])
@admin_required
def services_manage():
    if request.method == 'POST':
        action = (request.form.get('action') or '').strip()
        if action not in ('create', 'update'):
            flash("Invalid service action.", "danger")
            return redirect(url_for('services_manage'))

        ok_name, name, err = validators.validate_text_field(
            request.form.get('name', ''), 'Service name', required=True, min_len=2, max_len=100, require_alnum=True
        )
        if not ok_name:
            flash(err, "warning")
            return redirect(url_for('services_manage'))

        ok_cat, category, err = validators.validate_text_field(
            request.form.get('category', ''), 'Category', required=True, min_len=2, max_len=60, require_alnum=True
        )
        if not ok_cat:
            flash(err, "warning")
            return redirect(url_for('services_manage'))

        unit_type = (request.form.get('unit_type') or '').strip()
        if unit_type not in validators.ALLOWED_UNIT_TYPES:
            flash("Unit type must be one of: piece, kg, pair, or set.", "warning")
            return redirect(url_for('services_manage'))

        ok_price, price_zmw, err = validators.validate_number(
            request.form.get('price_zmw'), 'Price (ZMW)', min_val=0.01, max_val=100000.0, allow_zero=False
        )
        if not ok_price:
            flash(err, "warning")
            return redirect(url_for('services_manage'))

        ok_hrs, estimated_hours, err = validators.validate_number(
            request.form.get('estimated_hours'), 'Estimated turnaround hours', min_val=1, max_val=720, allow_zero=False, integer_only=True, default=24
        )
        if not ok_hrs:
            flash(err, "warning")
            return redirect(url_for('services_manage'))

        ok_desc, description, err = validators.validate_text_field(
            request.form.get('description', ''), 'Description', required=False, max_len=400
        )
        if not ok_desc:
            flash(err, "warning")
            return redirect(url_for('services_manage'))

        if action == 'create':
            models.create_service(name, category, unit_type, price_zmw, description, estimated_hours)
            flash(f"Service '{name}' added successfully!", "success")
        else:
            raw_sid = (request.form.get('service_id') or '').strip()
            if not raw_sid.isdigit() or not models.get_service_by_id(int(raw_sid)):
                flash("Selected service does not exist.", "danger")
                return redirect(url_for('services_manage'))
            service_id = int(raw_sid)
            is_active = 1 if request.form.get('is_active') == 'on' else 0
            models.update_service(service_id, name, category, unit_type, price_zmw, description, estimated_hours, is_active)
            flash(f"Service '{name}' updated successfully!", "success")

        return redirect(url_for('services_manage'))

    services = models.get_services()
    return render_template('services/index.html', services=services)

# ==========================================
# REPORTS & ANALYTICS (ADMIN)
# ==========================================
@app.route('/reports')
@admin_required
def reports():
    stats = models.get_dashboard_stats()
    all_orders = models.get_orders()
    all_payments = models.get_all_payments(limit=200)

    # Calculate debtors
    debtors = [o for o in all_orders if o['balance_due'] > 0]

    return render_template('reports/index.html', stats=stats, orders=all_orders, payments=all_payments, debtors=debtors)

@app.route('/reports/export-csv/<report_type>')
@admin_required
def export_csv(report_type):
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == 'orders':
        writer.writerow(['Order #', 'Customer Name', 'Phone', 'Date', 'Status', 'Payment Status', 'Total (ZMW)', 'Paid (ZMW)', 'Balance (ZMW)'])
        orders = models.get_orders()
        for o in orders:
            writer.writerow([
                o['order_number'], o['customer_name'], o['customer_phone'],
                o['order_date'], o['status'], o['payment_status'],
                o['total_amount'], o['paid_amount'], o['balance_due']
            ])
        filename = f"wash_zambia_orders_{datetime.now().strftime('%Y%m%d')}.csv"

    elif report_type == 'payments':
        writer.writerow(['Receipt #', 'Order #', 'Customer Name', 'Amount (ZMW)', 'Payment Method', 'Reference', 'Date'])
        payments = models.get_all_payments(limit=1000)
        for p in payments:
            writer.writerow([
                p['receipt_number'], p['order_number'], p['customer_name'],
                p['amount_zmw'], p['payment_method'], p['transaction_reference'],
                p['payment_date']
            ])
        filename = f"wash_zambia_payments_{datetime.now().strftime('%Y%m%d')}.csv"

    elif report_type == 'debtors':
        writer.writerow(['Order #', 'Customer Name', 'Phone', 'Total Amount (ZMW)', 'Paid Amount (ZMW)', 'Outstanding Balance (ZMW)', 'Status'])
        orders = models.get_orders()
        for o in orders:
            if o['balance_due'] > 0:
                writer.writerow([
                    o['order_number'], o['customer_name'], o['customer_phone'],
                    o['total_amount'], o['paid_amount'], o['balance_due'], o['status']
                ])
        filename = f"wash_zambia_debtors_{datetime.now().strftime('%Y%m%d')}.csv"
    else:
        abort(404)

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )

# ==========================================
# SYSTEM SETTINGS (ADMIN)
# ==========================================
@app.route('/settings', methods=['GET', 'POST'])
@admin_required
def system_settings():
    if request.method == 'POST':
        form_action = request.form.get('form_action', 'update_settings')

        if form_action == 'update_admin_credentials':
            admin_id = session['user']['id']
            current_password = request.form.get('current_password', '')
            raw_username = request.form.get('username', '').strip()
            raw_full_name = request.form.get('full_name', '').strip()
            raw_email = request.form.get('email', '').strip()
            raw_phone = request.form.get('phone', '').strip()
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')

            if not models.verify_user_password(admin_id, current_password):
                flash("Current administrator password is incorrect. Please try again.", "danger")
                return redirect(url_for('system_settings'))

            ok_user, new_username, err = validators.validate_username(raw_username)
            if not ok_user:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_name, full_name, err = validators.validate_full_name(raw_full_name)
            if not ok_name:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_email, email, err = validators.validate_email(raw_email, required=False)
            if not ok_email:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_phone, phone, err = validators.validate_zambian_mobile(raw_phone, required=False, label='Phone number')
            if not ok_phone:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            if new_password or confirm_password:
                ok_pwd, err = validators.validate_password(new_password, required=True, label='New password')
                if not ok_pwd:
                    flash(err, "warning")
                    return redirect(url_for('system_settings'))
                if new_password != confirm_password:
                    flash("New password and confirmation do not match.", "danger")
                    return redirect(url_for('system_settings'))

            ok, err = models.update_user_credentials(
                user_id=admin_id,
                username=new_username,
                full_name=full_name,
                email=email,
                phone=phone,
                new_password=new_password if new_password else None
            )
            if not ok:
                flash(err, "danger")
            else:
                session['user']['username'] = new_username
                session['user']['full_name'] = full_name
                session['user']['email'] = email
                session.modified = True
                flash("Your personal Administrator credentials have been updated successfully!", "success")
            return redirect(url_for('system_settings'))

        elif form_action == 'create_staff_user':
            raw_username = request.form.get('new_username', '').strip()
            password = request.form.get('new_password', '')
            raw_full_name = request.form.get('new_full_name', '').strip()
            raw_email = request.form.get('new_email', '').strip()
            raw_phone = request.form.get('new_phone', '').strip()
            role = (request.form.get('new_role') or 'staff').strip()
            if role not in ('admin', 'staff'):
                flash("Role must be either 'admin' or 'staff'.", "warning")
                return redirect(url_for('system_settings'))

            ok_user, username, err = validators.validate_username(raw_username)
            if not ok_user:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_pwd, err = validators.validate_password(password, required=True)
            if not ok_pwd:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_name, full_name, err = validators.validate_full_name(raw_full_name)
            if not ok_name:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_email, email, err = validators.validate_email(raw_email, required=False)
            if not ok_email:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_phone, phone, err = validators.validate_zambian_mobile(raw_phone, required=False, label='Phone number')
            if not ok_phone:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            _, err = models.create_user(username, password, full_name, email, phone, role=role)
            if err:
                flash(err, "danger")
            else:
                flash(f"New {role.upper()} account for {full_name} (@{username}) created!", "success")
            return redirect(url_for('system_settings'))

        elif form_action == 'send_test_email':
            raw_test_email = request.form.get('test_to_email', '').strip()
            ok_email, test_to_email, err = validators.validate_email(raw_test_email, required=True, label='Test recipient email')
            if not ok_email:
                flash(err, "warning")
                return redirect(url_for('system_settings'))
            res = messaging.send_test_email(test_to_email, settings=models.get_settings())
            if res['sent']:
                flash(f"Live test email sent successfully to {test_to_email}!", "success")
            else:
                flash(f"Failed to send test email: {res['error']}", "danger")
            return redirect(url_for('system_settings'))

        elif form_action == 'update_color_preference':
            allowed_accents = {'blue-pink', 'ocean-sky', 'indigo-violet', 'crimson-rose', 'slate-cobalt'}
            ui_theme = request.form.get('ui_theme', 'default').strip().lower()
            if ui_theme not in ('default', 'black'):
                ui_theme = 'default'
            ui_accent = request.form.get('ui_accent', 'blue-pink').strip().lower()
            if ui_accent not in allowed_accents:
                ui_accent = 'blue-pink'
            models.update_settings({'ui_theme': ui_theme, 'ui_accent': ui_accent})
            flash("Color preference updated and saved across your dashboard!", "success")
            return redirect(url_for('system_settings'))

        else:
            ok_bname, business_name, err = validators.validate_text_field(
                request.form.get('business_name', ''), 'Business name', required=True, min_len=2, max_len=120, require_alnum=True
            )
            if not ok_bname:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_tag, tagline, err = validators.validate_text_field(
                request.form.get('tagline', ''), 'Tagline', required=False, max_len=200
            )
            if not ok_tag:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            raw_store_phone = request.form.get('phone', '').strip()
            cleaned_store_phones = []
            if raw_store_phone:
                for part in [p.strip() for p in raw_store_phone.replace(',', '/').split('/') if p.strip()]:
                    ok_sp, norm_sp, err = validators.validate_zambian_mobile(part, required=True, label='Business phone')
                    if not ok_sp:
                        flash(err, "warning")
                        return redirect(url_for('system_settings'))
                    cleaned_store_phones.append(norm_sp)
            store_phone_str = ' / '.join(cleaned_store_phones)

            ok_semail, store_email, err = validators.validate_email(request.form.get('email', ''), required=False, label='Business email')
            if not ok_semail:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_mtn, momo_mtn, err = validators.validate_zambian_mobile(
                request.form.get('momo_mtn', ''), required=False, expected_network='MTN', label='MTN MoMo Merchant Number'
            )
            if not ok_mtn:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_airtel, momo_airtel, err = validators.validate_zambian_mobile(
                request.form.get('momo_airtel', ''), required=False, expected_network='Airtel', label='Airtel Money Merchant Number'
            )
            if not ok_airtel:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_zamtel, momo_zamtel, err = validators.validate_zambian_mobile(
                request.form.get('momo_zamtel', ''), required=False, expected_network='Zamtel', label='Zamtel Kwacha Merchant Number'
            )
            if not ok_zamtel:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_port, smtp_port, err = validators.validate_number(
                request.form.get('smtp_port', '587'), 'SMTP port', min_val=1, max_val=65535, allow_zero=False, integer_only=True, default=587
            )
            if not ok_port:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_brevo_email, brevo_sender_email, err = validators.validate_email(
                request.form.get('brevo_sender_email', ''), required=False, label='Brevo sender email'
            )
            if not ok_brevo_email:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            ok_smtp_email, smtp_username, err = validators.validate_email(
                request.form.get('smtp_username', ''), required=False, label='SMTP username email'
            )
            if not ok_smtp_email:
                flash(err, "warning")
                return redirect(url_for('system_settings'))

            email_provider = request.form.get('email_provider', 'brevo').strip().lower() or 'brevo'
            if email_provider not in ('brevo', 'smtp'):
                flash("Email provider must be either 'brevo' or 'smtp'.", "warning")
                return redirect(url_for('system_settings'))

            new_settings = {
                'business_name': business_name,
                'tagline': tagline,
                'phone': store_phone_str,
                'email': store_email or '',
                'address': request.form.get('address', '').strip(),
                'momo_mtn': momo_mtn or '',
                'momo_airtel': momo_airtel or '',
                'momo_zamtel': momo_zamtel or '',
                'operating_hours': request.form.get('operating_hours', '').strip(),
                'email_provider': email_provider,
                'brevo_sender_email': brevo_sender_email or '',
                'brevo_api_key': request.form.get('brevo_api_key', '').strip(),
                'smtp_host': request.form.get('smtp_host', '').strip() or 'smtp.gmail.com',
                'smtp_port': str(smtp_port),
                'smtp_username': smtp_username or '',
                'smtp_password': request.form.get('smtp_password', '').strip(),
                'smtp_from_name': request.form.get('smtp_from_name', '').strip() or ' Laundry',
            }
            models.update_settings(new_settings)
            flash("System settings updated successfully.", "success")
            return redirect(url_for('system_settings'))

    current_settings = models.get_settings()
    users = models.get_all_users()
    admin_profile = models.get_user_by_id(session['user']['id'])
    return render_template('settings.html', settings=current_settings, users=users, admin_profile=admin_profile)

if __name__ == '__main__':
    database.init_db()
    # Check if database has services, if not seed
    conn = database.get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM services")
    count = c.fetchone()[0]
    conn.close()
    if count == 0:
        import seed_data
        seed_data.seed_all()

    print("=" * 60)
    print(" Wash Zambia Laundry Management System is ready!")
    print(" Visit: http://127.0.0.1:5000 in your browser")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
