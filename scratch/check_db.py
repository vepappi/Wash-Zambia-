import sqlite3

conn = sqlite3.connect('wash_zambia.db')
cursor = conn.cursor()

cursor.execute("UPDATE users SET full_name = 'Thando Ncube' WHERE role = 'admin' OR full_name LIKE '%Victoria%'")
cursor.execute("UPDATE customers SET full_name = 'Thando Ncube' WHERE full_name LIKE '%Victoria%'")
conn.commit()

cursor.execute("SELECT id, username, full_name, role FROM users WHERE role = 'admin'")
print("Admin users:", cursor.fetchall())

conn.close()
