from database import get_db_connection, init_db, hash_password


def seed_all():
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    # Check if already seeded
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] > 0:
        print("Database already contains data. Skipping re-seed.")
        conn.close()
        return

    print("Seeding clean baseline configuration for Wash Zambia...")

    # 1. System Settings
    settings = [
        ('business_name', 'Wash Zambia Laundry & Dry Cleaning Services'),
        ('tagline', 'Crisp, Clean & Convenient Fabric Care'),
        ('phone', '0972621433 / 0764304163'),
        ('email', 'support@washzambia.com'),
        ('address', 'Plot 104, Rhodespark, Lusaka, Zambia'),
        ('currency', 'ZMW'),
        ('momo_mtn', '0764304163'),
        ('momo_airtel', '0972621433'),
        ('momo_zamtel', '0955738894'),
        ('operating_hours', 'Monday - Saturday: 07:00 - 18:30 | Sunday: 09:00 - 14:00'),
    ]
    for key, val in settings:
        cursor.execute("INSERT OR REPLACE INTO system_settings (key, value) VALUES (?, ?)", (key, val))

    # 2. Administrator Accounts Only (Clean Slate: no demo staff, test customers, or sample orders)
    users = [
        ('Thando', hash_password('Th@ndo10'), 'Thando Ncube', 'admin@washzambia.com', '0764304163', 'admin'),
        ('admin2', hash_password('admin123'), 'Mutinta Mwansa', 'admin2@washzambia.com', '0977223344', 'admin'),
    ]
    cursor.executemany("""
        INSERT INTO users (username, password_hash, full_name, email, phone, role)
        VALUES (?, ?, ?, ?, ?, ?)
    """, users)

    # 3. Laundry Services & Pricing (in Zambian Kwacha - ZMW)
    services = [
        # Everyday Washing & Ironing
        ('Regular Laundry (Wash, Dry & Fold)', 'Bulk Laundry', 'kg', 25.0, 'Standard everyday clothing washed, tumble dried and folded neatly.', 24),
        ('Wash & Iron Shirts / Blouses', 'Everyday Clothing', 'piece', 20.0, 'Laundered and pressed with crisp collars and cuffs.', 24),
        ('Wash & Iron Trousers / Jeans', 'Everyday Clothing', 'piece', 25.0, 'Washed, steam pressed with sharp creases.', 24),
        ('T-Shirts / Polos (Wash & Fold)', 'Everyday Clothing', 'piece', 15.0, 'Gentle wash and fold.', 24),
        ('Chitenge / Traditional Outfit (Wash & Press)', 'Traditional Fabrics', 'piece', 45.0, 'Special color-safe detergent, delicate cycle and steam finish.', 24),

        # Dry Cleaning
        ('Men 2-Piece Suit (Dry Clean & Press)', 'Dry Cleaning', 'set', 85.0, 'Professional eco dry cleaning and contour pressing for blazer and trousers.', 48),
        ('Men 3-Piece Suit (Dry Clean & Press)', 'Dry Cleaning', 'set', 110.0, 'Blazer, waistcoat, and trousers dry cleaned and finished.', 48),
        ('Blazer / Sports Jacket (Dry Clean)', 'Dry Cleaning', 'piece', 55.0, 'Full dry cleaning, stain treatment, and steam finish.', 48),
        ('Evening / Dinner Gown (Dry Clean)', 'Dry Cleaning', 'piece', 95.0, 'Specialist care for silk, satin, beads, and lace.', 48),
        ('Heavy Winter Coat / Trench Coat', 'Dry Cleaning', 'piece', 70.0, 'Deep dry cleaning, deodorizing, and fabric restoration.', 48),

        # Ironing & Pressing Only
        ('Ironing Only - Shirt / Blouse', 'Pressing Only', 'piece', 10.0, 'High-grade commercial steam pressing.', 12),
        ('Ironing Only - Trousers / Slacks', 'Pressing Only', 'piece', 12.0, 'Steam pressing with precise pleating.', 12),
        ('Ironing Only - Dress / Skirt', 'Pressing Only', 'piece', 15.0, 'Steam pressing and hanger packaging.', 12),

        # Household & Bedding
        ('Duvet / Comforter (Single)', 'Household Bedding', 'piece', 65.0, 'Deep anti-bacterial wash, sanitized and scented.', 36),
        ('Duvet / Comforter (Double / King)', 'Household Bedding', 'piece', 95.0, 'Heavy industrial drum wash and high-loft fluff drying.', 36),
        ('Bed Sheet & Pillowcase Set', 'Household Bedding', 'set', 40.0, 'Laundered, sanitized, pressed and folded.', 24),
        ('Heavy Blanket / Quilt', 'Household Bedding', 'piece', 75.0, 'Warm thermal wash and thorough fluff drying.', 36),
        ('Window Curtains / Drapes (per panel)', 'Household Bedding', 'piece', 40.0, 'Dust extraction, gentle cycle, and steam finishing.', 48),

        # Footwear & Accessories
        ('Sneakers / Trainers Deep Clean', 'Footwear', 'pair', 50.0, 'Hand scrubbed soles, uppers, laces, deodorized and sanitized.', 48),
    ]
    cursor.executemany("""
        INSERT INTO services (name, category, unit_type, price_zmw, description, estimated_hours)
        VALUES (?, ?, ?, ?, ?, ?)
    """, services)

    conn.commit()
    conn.close()
    print("Database initialized with admin accounts, settings, and services catalog.")


if __name__ == "__main__":
    seed_all()
