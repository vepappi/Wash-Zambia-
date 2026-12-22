import sqlite3
import os
import hashlib
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), 'wash_zambia.db')

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE,
        phone TEXT,
        role TEXT NOT NULL CHECK(role IN ('admin', 'staff', 'customer')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Customers Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        customer_code TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        phone TEXT NOT NULL,
        email TEXT,
        address TEXT,
        city TEXT DEFAULT 'Lusaka',
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
    );
    """)

    # Service Categories & Services Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS services (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL, -- Everyday Clothes, Dry Cleaning, Heavy/Bedding, Footwear, Ironing Only
        unit_type TEXT NOT NULL DEFAULT 'piece', -- piece, kg, pair, set
        price_zmw REAL NOT NULL,
        description TEXT,
        estimated_hours INTEGER DEFAULT 24,
        is_active INTEGER DEFAULT 1
    );
    """)

    # Orders Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_number TEXT UNIQUE NOT NULL, -- e.g., WZ-2026-0001
        customer_id INTEGER NOT NULL,
        staff_id INTEGER,
        order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        due_date TIMESTAMP,
        service_type TEXT NOT NULL DEFAULT 'Standard', -- Standard, Express (Same-Day)
        delivery_type TEXT NOT NULL DEFAULT 'Walk-in', -- Walk-in, Pickup & Delivery
        delivery_address TEXT,
        status TEXT NOT NULL DEFAULT 'Pending', 
        -- Pending, In Washing, Drying, Ironing & Pressing, Ready for Collection, Out for Delivery, Completed, Cancelled
        payment_status TEXT NOT NULL DEFAULT 'Unpaid', -- Unpaid, Partially Paid, Paid, Refunded
        subtotal REAL NOT NULL DEFAULT 0.0,
        express_fee REAL NOT NULL DEFAULT 0.0,
        delivery_fee REAL NOT NULL DEFAULT 0.0,
        discount REAL NOT NULL DEFAULT 0.0,
        total_amount REAL NOT NULL DEFAULT 0.0,
        paid_amount REAL NOT NULL DEFAULT 0.0,
        special_instructions TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
        FOREIGN KEY (staff_id) REFERENCES users (id) ON DELETE SET NULL
    );
    """)

    # Order Items Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        service_id INTEGER NOT NULL,
        item_name TEXT NOT NULL,
        quantity REAL NOT NULL DEFAULT 1.0,
        unit_price REAL NOT NULL,
        total_price REAL NOT NULL,
        item_notes TEXT,
        FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
        FOREIGN KEY (service_id) REFERENCES services (id) ON DELETE RESTRICT
    );
    """)

    # Payments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_number TEXT UNIQUE NOT NULL, -- e.g., RCP-2026-0001
        order_id INTEGER NOT NULL,
        customer_id INTEGER NOT NULL,
        recorded_by INTEGER,
        amount_zmw REAL NOT NULL,
        payment_method TEXT NOT NULL, 
        -- MTN Mobile Money, Airtel Money, Zamtel Kwacha, Cash, Bank Transfer / Card
        transaction_reference TEXT,
        payment_notes TEXT,
        payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE RESTRICT,
        FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
        FOREIGN KEY (recorded_by) REFERENCES users (id) ON DELETE SET NULL
    );
    """)

    # Order Status History / Tracking Timeline Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_tracking_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        old_status TEXT,
        new_status TEXT NOT NULL,
        changed_by INTEGER,
        change_note TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
        FOREIGN KEY (changed_by) REFERENCES users (id) ON DELETE SET NULL
    );
    """)

    # System Settings Table (Store hours, Contact, Zambian Phone, MoMo Merchant Numbers)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS system_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """)

    # One-Time Account Recovery Login Keys Table
    cursor.execute("""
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

    cols = [row[1] for row in cursor.execute("PRAGMA table_info(login_keys)").fetchall()]
    if 'channel' not in cols:
        cursor.execute("ALTER TABLE login_keys ADD COLUMN channel TEXT NOT NULL DEFAULT 'sms'")

    conn.commit()
    conn.close()
    print("Database tables initialized successfully.")

if __name__ == "__main__":
    init_db()
