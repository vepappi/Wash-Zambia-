import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from database import get_db_connection, hash_password
import validators

# ==========================================
# AUTHENTICATION & USERS
# ==========================================
def authenticate_user(username, password):
    ident = (username or '').strip()
    if not ident or not password:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    pwd_hash = hash_password(password)
    cursor.execute("""
        SELECT * FROM users
        WHERE (LOWER(username) = LOWER(?) OR (email IS NOT NULL AND LOWER(TRIM(email)) = LOWER(?)))
          AND password_hash = ?
    """, (ident, ident, pwd_hash))
    user = cursor.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return user

def get_all_users():
    conn = get_db_connection()
    users = conn.execute("SELECT id, username, full_name, email, phone, role, created_at FROM users ORDER BY id DESC").fetchall()
    conn.close()
    return users

def check_user_availability(username: str, email: str = None, exclude_user_id: int = None):
    """Check whether username and non-empty email are available. Returns (ok: bool, error: str | None)."""
    clean_username = (username or '').strip()
    clean_email = (email or '').strip().lower() or None

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if exclude_user_id is not None:
            u_dup = cursor.execute(
                "SELECT id FROM users WHERE LOWER(username) = LOWER(?) AND id != ?",
                (clean_username, exclude_user_id),
            ).fetchone()
        else:
            u_dup = cursor.execute(
                "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
                (clean_username,),
            ).fetchone()
        if u_dup:
            return False, "That username is already taken. Please choose another username."

        if clean_email is not None:
            if exclude_user_id is not None:
                e_dup = cursor.execute(
                    "SELECT id FROM users WHERE email IS NOT NULL AND LOWER(email) = LOWER(?) AND id != ?",
                    (clean_email, exclude_user_id),
                ).fetchone()
            else:
                e_dup = cursor.execute(
                    "SELECT id FROM users WHERE email IS NOT NULL AND LOWER(email) = LOWER(?)",
                    (clean_email,),
                ).fetchone()
            if e_dup:
                return False, "An account with that email address already exists. Please log in instead."
        return True, None
    finally:
        conn.close()


def clean_otp_digits(raw_code: str) -> str:
    """Normalize a WZ-XXXXXX or numeric OTP input into uppercase stripped digits."""
    cleaned = (raw_code or '').strip().upper()
    if cleaned.startswith('WZ'):
        cleaned = cleaned[2:]
    return cleaned.replace('-', '').replace(' ', '')


def create_user(username, password, full_name, email, phone, role='customer', is_prehashed=False):
    clean_username = (username or '').strip()
    clean_full_name = (full_name or '').strip()
    clean_email = (email or '').strip().lower() or None
    clean_phone = (phone or '').strip() or None

    ok, err = check_user_availability(clean_username, clean_email)
    if not ok:
        return None, err

    pwd_hash = password if is_prehashed else hash_password(password)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO users (username, password_hash, full_name, email, phone, role)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (clean_username, pwd_hash, clean_full_name, clean_email, clean_phone, role))
        user_id = cursor.lastrowid
        conn.commit()
        return user_id, None
    except sqlite3.IntegrityError:
        return None, "Username or email already exists."
    finally:
        conn.close()

def verify_user_password(user_id, password):
    conn = get_db_connection()
    user = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if not user:
        return False
    return user['password_hash'] == hash_password(password)

def update_user_credentials(user_id, username, full_name, email=None, phone=None, new_password=None):
    clean_username = (username or '').strip()
    clean_full_name = (full_name or '').strip()
    clean_email = (email or '').strip().lower() or None
    clean_phone = (phone or '').strip() or None

    ok, err = check_user_availability(clean_username, clean_email, exclude_user_id=user_id)
    if not ok:
        return False, err.replace("already exists. Please log in instead.", "is already in use by another account.").replace("already taken. Please choose another username.", "is already in use by another account.")

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if new_password:
            cursor.execute("""
                UPDATE users
                SET username = ?, password_hash = ?, full_name = ?, email = ?, phone = ?
                WHERE id = ?
            """, (clean_username, hash_password(new_password), clean_full_name, clean_email, clean_phone, user_id))
        else:
            cursor.execute("""
                UPDATE users
                SET username = ?, full_name = ?, email = ?, phone = ?
                WHERE id = ?
            """, (clean_username, clean_full_name, clean_email, clean_phone, user_id))
        conn.commit()
        return True, None
    except sqlite3.IntegrityError:
        return False, "That username or email is already in use by another account."
    finally:
        conn.close()

def normalize_phone(phone: str) -> str:
    """Normalize Zambian mobile numbers so 097... and +26097... match consistently."""
    return validators.normalize_zambian_phone(phone)

def format_e164_zambia(phone: str) -> str:
    """Format a Zambian phone number into E.164 format (+260XXXXXXXXX)."""
    norm = normalize_phone(phone)
    if norm.startswith('0') and len(norm) == 10:
        return '+260' + norm[1:]
    if norm.startswith('260') and len(norm) == 12:
        return '+' + norm
    return '+' + norm if norm else ''

def mask_phone(phone: str) -> str:
    """Return a masked representation of a mobile number, keeping only the last 4 digits."""
    clean = re.sub(r'\D', '', phone or '') or (phone or '').strip()
    if len(clean) >= 4:
        return '******' + clean[-4:]
    return '****'

def mask_email(email: str) -> str:
    """Return a masked representation of an email address (e.g. th***@gmail.com)."""
    addr = (email or '').strip()
    if '@' not in addr:
        return '***'
    local, domain = addr.split('@', 1)
    prefix = local[:2] if len(local) > 2 else local[:1]
    return f"{prefix}***@{domain}"

def ensure_login_keys_table(conn):
    """Ensure the login_keys table and channel column exist for account recovery."""
    conn.execute("""
    CREATE TABLE IF NOT EXISTS login_keys (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        phone TEXT NOT NULL,
        channel TEXT NOT NULL DEFAULT 'sms',
        key_hash TEXT NOT NULL,
        expires_at TIMESTAMP NOT NULL,
        used INTEGER NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    );
    """)
    cols = [row[1] for row in conn.execute("PRAGMA table_info(login_keys)").fetchall()]
    if 'channel' not in cols:
        conn.execute("ALTER TABLE login_keys ADD COLUMN channel TEXT NOT NULL DEFAULT 'sms'")

def find_users_by_phone(phone: str):
    """Find user accounts matching a registered mobile number (checking users and customers)."""
    norm = normalize_phone(phone)
    if not norm or len(norm) < 7:
        return []

    conn = get_db_connection()
    matched = []
    seen_ids = set()

    users_rows = conn.execute(
        "SELECT * FROM users WHERE phone IS NOT NULL AND TRIM(phone) != '' ORDER BY id ASC"
    ).fetchall()
    for u in users_rows:
        if normalize_phone(u['phone']) == norm and u['id'] not in seen_ids:
            matched.append(u)
            seen_ids.add(u['id'])

    cust_rows = conn.execute(
        "SELECT c.phone AS cust_phone, u.* FROM customers c JOIN users u ON c.user_id = u.id "
        "WHERE c.phone IS NOT NULL AND TRIM(c.phone) != '' ORDER BY u.id ASC"
    ).fetchall()
    for row in cust_rows:
        if row['id'] not in seen_ids and normalize_phone(row['cust_phone']) == norm:
            matched.append(row)
            seen_ids.add(row['id'])

    conn.close()
    return matched

def find_users_by_email(email: str):
    """Find user accounts matching a registered email address (checking users and customers)."""
    target = (email or '').strip().lower()
    if not target or '@' not in target:
        return []

    conn = get_db_connection()
    matched = []
    seen_ids = set()

    for u in conn.execute(
        "SELECT * FROM users WHERE email IS NOT NULL AND LOWER(TRIM(email)) = ? ORDER BY id ASC",
        (target,)
    ).fetchall():
        matched.append(u)
        seen_ids.add(u['id'])

    for row in conn.execute(
        "SELECT u.* FROM customers c JOIN users u ON c.user_id = u.id "
        "WHERE c.email IS NOT NULL AND LOWER(TRIM(c.email)) = ? ORDER BY u.id ASC",
        (target,)
    ).fetchall():
        if row['id'] not in seen_ids:
            matched.append(row)
            seen_ids.add(row['id'])

    conn.close()
    return matched

def create_login_key(user_id: int, phone: str, channel: str = 'email', ttl_minutes: int = 10):
    """Invalidate prior unused keys for user_id, create a new 6-digit one-time login key."""
    conn = get_db_connection()
    ensure_login_keys_table(conn)
    cursor = conn.cursor()

    cursor.execute("UPDATE login_keys SET used = 1 WHERE user_id = ? AND used = 0", (user_id,))

    delivery_channel = channel if channel in ('email', 'whatsapp', 'sms') else 'email'
    digits = f"{secrets.randbelow(1000000):06d}"
    login_key = f"WZ-{digits}"
    key_hash = hash_password(digits)
    expires_at = datetime.now() + timedelta(minutes=ttl_minutes)
    expires_at_str = expires_at.strftime('%Y-%m-%d %H:%M:%S')

    cursor.execute("""
        INSERT INTO login_keys (user_id, phone, channel, key_hash, expires_at)
        VALUES (?, ?, ?, ?, ?)
    """, (user_id, phone, delivery_channel, key_hash, expires_at_str))
    key_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return key_id, login_key, expires_at

def verify_login_key(user_id: int, raw_key: str):
    """Verify a one-time login key for account recovery. Returns (ok: bool, message: str)."""
    conn = get_db_connection()
    ensure_login_keys_table(conn)
    cursor = conn.cursor()

    cleaned_key = clean_otp_digits(raw_key)

    row = cursor.execute(
        "SELECT * FROM login_keys WHERE user_id = ? AND used = 0 ORDER BY id DESC LIMIT 1",
        (user_id,)
    ).fetchone()

    if not row:
        conn.close()
        return False, "No active login key found. Please request a new login key."

    expires_dt = datetime.strptime(row['expires_at'], '%Y-%m-%d %H:%M:%S')
    if datetime.now() > expires_dt:
        cursor.execute("UPDATE login_keys SET used = 1 WHERE id = ?", (row['id'],))
        conn.commit()
        conn.close()
        return False, "Your login key has expired. Please request a new one."

    if row['attempts'] >= 5:
        cursor.execute("UPDATE login_keys SET used = 1 WHERE id = ?", (row['id'],))
        conn.commit()
        conn.close()
        return False, "Too many failed attempts. Please request a new login key."

    if hash_password(cleaned_key) != row['key_hash']:
        new_attempts = row['attempts'] + 1
        mark_used = 1 if new_attempts >= 5 else 0
        cursor.execute(
            "UPDATE login_keys SET attempts = ?, used = ? WHERE id = ?",
            (new_attempts, mark_used, row['id'])
        )
        conn.commit()
        conn.close()
        return False, "Invalid login key. Please check the key and try again."

    cursor.execute("UPDATE login_keys SET used = 1 WHERE id = ?", (row['id'],))
    conn.commit()
    conn.close()
    return True, "Login key verified."

def update_user_password(user_id: int, new_password: str):
    """Update a user's password hash."""
    conn = get_db_connection()
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (hash_password(new_password), user_id)
    )
    conn.commit()
    conn.close()

# ==========================================
# CUSTOMERS
# ==========================================
def get_customers(search_query=None):
    conn = get_db_connection()
    if search_query:
        query = """
            SELECT c.*, 
                   u.username as account_username,
                   u.created_at as account_created_at,
                   COUNT(o.id) as total_orders,
                   COALESCE(SUM(o.total_amount), 0) as total_spent,
                   COALESCE(SUM(o.total_amount - o.paid_amount), 0) as total_balance
            FROM customers c
            LEFT JOIN users u ON c.user_id = u.id
            LEFT JOIN orders o ON c.id = o.customer_id
            WHERE c.full_name LIKE ? OR c.phone LIKE ? OR c.customer_code LIKE ? OR c.email LIKE ? OR u.username LIKE ?
            GROUP BY c.id
            ORDER BY c.created_at DESC
        """
        wildcard = f"%{search_query}%"
        customers = conn.execute(query, (wildcard, wildcard, wildcard, wildcard, wildcard)).fetchall()
    else:
        query = """
            SELECT c.*, 
                   u.username as account_username,
                   u.created_at as account_created_at,
                   COUNT(o.id) as total_orders,
                   COALESCE(SUM(o.total_amount), 0) as total_spent,
                   COALESCE(SUM(o.total_amount - o.paid_amount), 0) as total_balance
            FROM customers c
            LEFT JOIN users u ON c.user_id = u.id
            LEFT JOIN orders o ON c.id = o.customer_id
            GROUP BY c.id
            ORDER BY c.created_at DESC
        """
        customers = conn.execute(query).fetchall()
    conn.close()
    return customers

def get_customer_by_id(customer_id):
    conn = get_db_connection()
    customer = conn.execute("""
        SELECT c.*, u.username as account_username, u.created_at as account_created_at
        FROM customers c
        LEFT JOIN users u ON c.user_id = u.id
        WHERE c.id = ?
    """, (customer_id,)).fetchone()
    conn.close()
    return customer

def get_customer_by_user_id(user_id):
    conn = get_db_connection()
    customer = conn.execute("SELECT * FROM customers WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return customer

def create_customer(full_name, phone, email=None, address=None, city='Lusaka', notes=None, user_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()

    clean_email = (email or '').strip().lower() or None

    # Generate sequential customer code safely even if earlier customers were deleted
    max_num = 0
    for row in cursor.execute("SELECT customer_code FROM customers WHERE customer_code LIKE 'CUST-%'").fetchall():
        suffix = row['customer_code'].split('-', 1)[1]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))
    customer_code = f"CUST-{max_num + 1:03d}"

    cursor.execute("""
        INSERT INTO customers (user_id, customer_code, full_name, phone, email, address, city, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, customer_code, full_name, phone, clean_email, address, city, notes))
    cust_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return cust_id, customer_code

def update_customer(customer_id, full_name, phone, email, address, city, notes):
    clean_email = (email or '').strip().lower() or None
    conn = get_db_connection()
    conn.execute("""
        UPDATE customers
        SET full_name = ?, phone = ?, email = ?, address = ?, city = ?, notes = ?
        WHERE id = ?
    """, (full_name, phone, clean_email, address, city, notes, customer_id))
    conn.commit()
    conn.close()

def delete_customer(customer_id, force=False):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Check customer existence
        cust = cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if not cust:
            conn.close()
            return False, "Customer record not found."

        cust_name = cust['full_name']
        cust_code = cust['customer_code']

        # Check existing orders
        cursor.execute("SELECT COUNT(*) FROM orders WHERE customer_id = ?", (customer_id,))
        order_count = cursor.fetchone()[0]

        if order_count > 0 and not force:
            conn.close()
            return False, f"Cannot delete: Customer '{cust_name}' has {order_count} active or historical order(s). Check 'Delete all order records' to purge."

        if force and order_count > 0:
            # Delete tracking logs, items, payments, and orders for this customer
            cursor.execute("SELECT id FROM orders WHERE customer_id = ?", (customer_id,))
            order_ids = [r[0] for r in cursor.fetchall()]
            for oid in order_ids:
                cursor.execute("DELETE FROM order_tracking_logs WHERE order_id = ?", (oid,))
                cursor.execute("DELETE FROM order_items WHERE order_id = ?", (oid,))
            # Delete all payments referencing customer or customer's orders
            cursor.execute("DELETE FROM payments WHERE customer_id = ? OR order_id IN (SELECT id FROM orders WHERE customer_id = ?)", (customer_id, customer_id))
            cursor.execute("DELETE FROM orders WHERE customer_id = ?", (customer_id,))

        # Delete associated customer user account if exists
        if cust['user_id']:
            cursor.execute("DELETE FROM users WHERE id = ? AND role = 'customer'", (cust['user_id'],))

        cursor.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        conn.commit()
        conn.close()
        return True, f"Customer '{cust_name}' ({cust_code}) record deleted successfully."
    except Exception as e:
        conn.rollback()
        conn.close()
        return False, str(e)

def add_order_tracking_log(order_id, note, changed_by=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    order = cursor.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
    if order:
        cursor.execute("""
            INSERT INTO order_tracking_logs (order_id, old_status, new_status, changed_by, change_note)
            VALUES (?, ?, ?, ?, ?)
        """, (order_id, order['status'], order['status'], changed_by, note))
        conn.commit()
    conn.close()

# ==========================================
# LAUNDRY SERVICES & CATALOG
# ==========================================
def get_services(active_only=False):
    conn = get_db_connection()
    if active_only:
        services = conn.execute("SELECT * FROM services WHERE is_active = 1 ORDER BY category, name").fetchall()
    else:
        services = conn.execute("SELECT * FROM services ORDER BY category, name").fetchall()
    conn.close()
    return services

def get_service_by_id(service_id):
    conn = get_db_connection()
    svc = conn.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()
    conn.close()
    return svc

def create_service(name, category, unit_type, price_zmw, description, estimated_hours=24):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO services (name, category, unit_type, price_zmw, description, estimated_hours)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, category, unit_type, float(price_zmw), description, int(estimated_hours)))
    svc_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return svc_id

def update_service(service_id, name, category, unit_type, price_zmw, description, estimated_hours, is_active):
    conn = get_db_connection()
    conn.execute("""
        UPDATE services
        SET name = ?, category = ?, unit_type = ?, price_zmw = ?, description = ?, estimated_hours = ?, is_active = ?
        WHERE id = ?
    """, (name, category, unit_type, float(price_zmw), description, int(estimated_hours), int(is_active), service_id))
    conn.commit()
    conn.close()

# ==========================================
# ORDERS
# ==========================================
def generate_order_number():
    conn = get_db_connection()
    cursor = conn.cursor()
    year = datetime.now().year
    prefix = f"WZ-{year}-"
    max_num = 1000
    for row in cursor.execute("SELECT order_number FROM orders WHERE order_number LIKE ?", (f"{prefix}%",)).fetchall():
        suffix = row['order_number'][len(prefix):]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))
    conn.close()
    return f"{prefix}{max_num + 1}"

def create_order(customer_id, staff_id, items, service_type='Standard', 
                 delivery_type='Walk-in', delivery_address='', due_date=None, 
                 express_fee=0.0, delivery_fee=0.0, discount=0.0, special_instructions=''):
    conn = get_db_connection()
    cursor = conn.cursor()

    order_number = generate_order_number()
    subtotal = sum(float(item['unit_price']) * float(item['quantity']) for item in items)
    total_amount = max(0.0, subtotal + float(express_fee) + float(delivery_fee) - float(discount))

    cursor.execute("""
        INSERT INTO orders (
            order_number, customer_id, staff_id, order_date, due_date,
            service_type, delivery_type, delivery_address, status, payment_status,
            subtotal, express_fee, delivery_fee, discount, total_amount, paid_amount,
            special_instructions
        ) VALUES (
            ?, ?, ?, CURRENT_TIMESTAMP, ?,
            ?, ?, ?, 'Pending', 'Unpaid',
            ?, ?, ?, ?, ?, 0.0,
            ?
        )
    """, (
        order_number, customer_id, staff_id, due_date,
        service_type, delivery_type, delivery_address,
        subtotal, float(express_fee), float(delivery_fee), float(discount), total_amount,
        special_instructions
    ))
    order_id = cursor.lastrowid

    # Insert items
    for it in items:
        unit_price = float(it['unit_price'])
        qty = float(it['quantity'])
        total_price = unit_price * qty
        cursor.execute("""
            INSERT INTO order_items (order_id, service_id, item_name, quantity, unit_price, total_price, item_notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (order_id, it['service_id'], it['item_name'], qty, unit_price, total_price, it.get('item_notes', '')))

    # Initial tracking log
    cursor.execute("""
        INSERT INTO order_tracking_logs (order_id, old_status, new_status, changed_by, change_note)
        VALUES (?, NULL, 'Pending', ?, 'Order registered in the system.')
    """, (order_id, staff_id))

    conn.commit()
    conn.close()
    return order_id, order_number

def get_orders(status_filter=None, payment_filter=None, search_query=None, customer_id=None):
    conn = get_db_connection()
    query = """
        SELECT o.*, 
               c.full_name as customer_name, c.phone as customer_phone, c.customer_code,
               u.full_name as staff_name,
               (o.total_amount - o.paid_amount) as balance_due,
               COUNT(oi.id) as total_items
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        LEFT JOIN users u ON o.staff_id = u.id
        LEFT JOIN order_items oi ON o.id = oi.order_id
        WHERE 1=1
    """
    params = []

    if customer_id:
        query += " AND o.customer_id = ?"
        params.append(customer_id)

    if status_filter and status_filter != 'All':
        query += " AND o.status = ?"
        params.append(status_filter)

    if payment_filter and payment_filter != 'All':
        query += " AND o.payment_status = ?"
        params.append(payment_filter)

    if search_query:
        query += " AND (o.order_number LIKE ? OR c.full_name LIKE ? OR c.phone LIKE ?)"
        wildcard = f"%{search_query}%"
        params.extend([wildcard, wildcard, wildcard])

    query += " GROUP BY o.id ORDER BY o.id DESC"

    orders = conn.execute(query, params).fetchall()
    conn.close()
    return orders

def get_order_by_id(order_id):
    conn = get_db_connection()
    query = """
        SELECT o.*, 
               c.full_name as customer_name, c.phone as customer_phone, c.email as customer_email,
               c.address as customer_address, c.customer_code,
               u.full_name as staff_name,
               (o.total_amount - o.paid_amount) as balance_due
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        LEFT JOIN users u ON o.staff_id = u.id
        WHERE o.id = ?
    """
    order = conn.execute(query, (order_id,)).fetchone()
    conn.close()
    return order

def get_order_by_number(order_number):
    conn = get_db_connection()
    query = """
        SELECT o.*, 
               c.full_name as customer_name, c.phone as customer_phone, c.email as customer_email,
               c.address as customer_address, c.customer_code,
               u.full_name as staff_name,
               (o.total_amount - o.paid_amount) as balance_due
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        LEFT JOIN users u ON o.staff_id = u.id
        WHERE o.order_number = ?
    """
    order = conn.execute(query, (order_number.strip().upper(),)).fetchone()
    conn.close()
    return order

def get_order_items(order_id):
    conn = get_db_connection()
    items = conn.execute("""
        SELECT oi.*, s.category, s.unit_type
        FROM order_items oi
        JOIN services s ON oi.service_id = s.id
        WHERE oi.order_id = ?
    """, (order_id,)).fetchall()
    conn.close()
    return items

def get_order_tracking_logs(order_id):
    conn = get_db_connection()
    logs = conn.execute("""
        SELECT tl.*, u.full_name as staff_name
        FROM order_tracking_logs tl
        LEFT JOIN users u ON tl.changed_by = u.id
        WHERE tl.order_id = ?
        ORDER BY tl.created_at ASC
    """, (order_id,)).fetchall()
    conn.close()
    return logs

def update_order_status(order_id, new_status, changed_by=None, change_note=''):
    if new_status not in validators.ALLOWED_ORDER_STATUSES:
        return False

    conn = get_db_connection()
    cursor = conn.cursor()

    order = cursor.execute("SELECT status FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return False

    old_status = order['status']
    if old_status != new_status:
        cursor.execute("""
            UPDATE orders
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (new_status, order_id))

        cursor.execute("""
            INSERT INTO order_tracking_logs (order_id, old_status, new_status, changed_by, change_note)
            VALUES (?, ?, ?, ?, ?)
        """, (order_id, old_status, new_status, changed_by, change_note or f"Status changed to {new_status}"))

        conn.commit()
    conn.close()
    return True

# ==========================================
# PAYMENTS
# ==========================================
def generate_receipt_number():
    conn = get_db_connection()
    cursor = conn.cursor()
    year = datetime.now().year
    prefix = f"RCP-{year}-"
    max_num = 1000
    for row in cursor.execute("SELECT receipt_number FROM payments WHERE receipt_number LIKE ?", (f"{prefix}%",)).fetchall():
        suffix = row['receipt_number'][len(prefix):]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))
    conn.close()
    return f"{prefix}{max_num + 1}"

def record_payment(order_id, amount_zmw, payment_method, transaction_reference='', payment_notes='', recorded_by=None):
    ok_amt, clean_amt, err = validators.validate_number(
        amount_zmw, 'Payment amount', min_val=0.01, max_val=1000000.0, allow_zero=False
    )
    if not ok_amt:
        return None, err

    clean_method = (payment_method or '').strip()
    if clean_method not in validators.ALLOWED_STAFF_PAYMENT_METHODS:
        return None, "Invalid payment method."

    conn = get_db_connection()
    cursor = conn.cursor()

    order = cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        return None, "Order not found"

    balance_due = float(order['total_amount']) - float(order['paid_amount'])
    if balance_due <= 0:
        conn.close()
        return None, "Order is already paid in full."

    if clean_amt > balance_due + 0.01:
        conn.close()
        return None, f"Payment amount (K{clean_amt:,.2f}) exceeds remaining balance (K{balance_due:,.2f})."

    amount_zmw = min(clean_amt, balance_due)
    receipt_number = generate_receipt_number()

    cursor.execute("""
        INSERT INTO payments (
            receipt_number, order_id, customer_id, recorded_by,
            amount_zmw, payment_method, transaction_reference, payment_notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        receipt_number, order_id, order['customer_id'], recorded_by,
        amount_zmw, clean_method, (transaction_reference or '').strip(), (payment_notes or '').strip()
    ))

    # Recalculate total paid
    cursor.execute("SELECT SUM(amount_zmw) FROM payments WHERE order_id = ?", (order_id,))
    total_paid = cursor.fetchone()[0] or 0.0

    total_amount = float(order['total_amount'])
    if total_paid >= total_amount:
        new_pay_status = 'Paid'
    elif total_paid > 0:
        new_pay_status = 'Partially Paid'
    else:
        new_pay_status = 'Unpaid'

    cursor.execute("""
        UPDATE orders
        SET paid_amount = ?, payment_status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (total_paid, new_pay_status, order_id))

    conn.commit()
    conn.close()
    return receipt_number, None

def get_order_payments(order_id):
    conn = get_db_connection()
    payments = conn.execute("""
        SELECT p.*, u.full_name as staff_name
        FROM payments p
        LEFT JOIN users u ON p.recorded_by = u.id
        WHERE p.order_id = ?
        ORDER BY p.payment_date DESC
    """, (order_id,)).fetchall()
    conn.close()
    return payments

def get_all_payments(limit=50):
    conn = get_db_connection()
    payments = conn.execute("""
        SELECT p.*, o.order_number, c.full_name as customer_name, c.phone as customer_phone,
               u.full_name as staff_name
        FROM payments p
        JOIN orders o ON p.order_id = o.id
        JOIN customers c ON p.customer_id = c.id
        LEFT JOIN users u ON p.recorded_by = u.id
        ORDER BY p.payment_date DESC
        LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return payments

# ==========================================
# DASHBOARD, REPORTING & ANALYTICS
# ==========================================
def get_dashboard_stats():
    conn = get_db_connection()
    stats = {}

    stats['total_orders'] = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    stats['active_orders'] = conn.execute("SELECT COUNT(*) FROM orders WHERE status NOT IN ('Completed', 'Cancelled')").fetchone()[0]
    stats['ready_orders'] = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'Ready for Collection'").fetchone()[0]
    stats['pending_orders'] = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'Pending'").fetchone()[0]
    stats['total_customers'] = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    
    # Financial metrics
    stats['total_revenue'] = conn.execute("SELECT COALESCE(SUM(amount_zmw), 0) FROM payments").fetchone()[0]
    stats['outstanding_balance'] = conn.execute("SELECT COALESCE(SUM(total_amount - paid_amount), 0) FROM orders WHERE payment_status != 'Paid'").fetchone()[0]
    
    today_str = datetime.now().strftime('%Y-%m-%d')
    stats['today_revenue'] = conn.execute("SELECT COALESCE(SUM(amount_zmw), 0) FROM payments WHERE DATE(payment_date) = ?", (today_str,)).fetchone()[0]
    stats['today_orders'] = conn.execute("SELECT COUNT(*) FROM orders WHERE DATE(order_date) = ?", (today_str,)).fetchone()[0]

    # Status distribution
    status_rows = conn.execute("""
        SELECT status, COUNT(*) as cnt 
        FROM orders 
        GROUP BY status
    """).fetchall()
    stats['status_distribution'] = {row['status']: row['cnt'] for row in status_rows}

    # Payment method breakdown
    pay_rows = conn.execute("""
        SELECT payment_method, SUM(amount_zmw) as total, COUNT(*) as cnt
        FROM payments
        GROUP BY payment_method
    """).fetchall()
    stats['payment_methods'] = [dict(row) for row in pay_rows]

    # Recent orders
    recent_orders = conn.execute("""
        SELECT o.*, c.full_name as customer_name, c.phone as customer_phone
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        ORDER BY o.id DESC
        LIMIT 6
    """).fetchall()
    stats['recent_orders'] = recent_orders

    # Popular services
    popular_services = conn.execute("""
        SELECT s.name, s.category, COUNT(oi.id) as order_count, SUM(oi.quantity) as total_qty, SUM(oi.total_price) as total_earned
        FROM order_items oi
        JOIN services s ON oi.service_id = s.id
        GROUP BY s.id
        ORDER BY total_qty DESC
        LIMIT 5
    """).fetchall()
    stats['popular_services'] = popular_services

    conn.close()
    return stats

def get_settings():
    conn = get_db_connection()
    rows = conn.execute("SELECT key, value FROM system_settings").fetchall()
    conn.close()
    return {r['key']: r['value'] for r in rows}

def update_settings(settings_dict):
    conn = get_db_connection()
    cursor = conn.cursor()
    for k, v in settings_dict.items():
        cursor.execute("INSERT OR REPLACE INTO system_settings (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    conn.close()
