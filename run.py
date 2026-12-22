#!/usr/bin/env python3
"""
Wash Zambia - Computerised Laundry Management System
Entrypoint Script
"""
import sys
import webbrowser
import threading
import time
from app import app
import database
import seed_data

import os
import subprocess

def open_browser():
    time.sleep(1.5)
    url = "http://127.0.0.1:5000"
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe")
    ]
    opened = False
    for cp in chrome_paths:
        if os.path.isfile(cp):
            try:
                subprocess.Popen([cp, url])
                print(f"\n[Wash Zambia] Launched Google Chrome at {url}")
                opened = True
                break
            except Exception:
                pass
    if not opened:
        print(f"\n[Wash Zambia] Opening default browser at {url} ...")
        webbrowser.open(url)

def main():
    print("=" * 70)
    print("   WASH ZAMBIA - COMPUTERISED LAUNDRY MANAGEMENT SYSTEM")
    print("   Plot 104, Rhodespark, Lusaka, Zambia")
    print("=" * 70)
    
    # Initialize and seed database if necessary
    database.init_db()
    conn = database.get_db_connection()
    count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
    conn.close()
    if count == 0:
        print("[Wash Zambia] Populating initial system data & services catalog...")
        seed_data.seed_all()
    else:
        print("[Wash Zambia] Database loaded with existing records.")

    print("\nStarting Web Application Server...")
    print("Customer Portal:      http://127.0.0.1:5000/login")
    print("Admin / Staff Portal: http://127.0.0.1:5000/admin/login")
    print("Visit homepage:       http://127.0.0.1:5000")
    print("=" * 70 + "\n")

    # Start browser in background
    if "--no-browser" not in sys.argv:
        threading.Thread(target=open_browser, daemon=True).start()

    app.run(host="0.0.0.0", port=5000, debug=False)

if __name__ == "__main__":
    main()
