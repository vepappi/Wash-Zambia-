# Wash Zambia - Computerised Laundry Management System (CLMS)

A web-based **Computerised Laundry Management System** designed and built specifically according to the **Wash Zambia Project Proposal**.

---

## 📋 Executive Overview & Alignment with Project Proposal

| Proposal Objective / Requirement | System Implementation |
|---|---|
| **Objective 1: Customer Registration & Management** | Electronic customer database with unique customer codes (`CUST-001`), phone numbers, Lusaka residential addresses, special fabric preferences, and order history. |
| **Objective 2: Laundry Order Recording & Management** | Multi-item intake with automatic price calculation in Zambian Kwacha (ZMW), turnaround scheduling, service speeds (Standard 24h & Express Same-Day), printable order invoices, and printable garment/bag tags. |
| **Objective 3: Payment Recording & Tracking** | Electronic payment recording against specific orders, supporting **MTN Mobile Money**, **Airtel Money**, **Zamtel Kwacha**, **Cash**, and **Cards**, tracking deposits, receipts (`RCP-2026-0001`), and outstanding debtor balances. |
| **Order Status Tracking** | Real-time lifecycle progression: `Pending` &rarr; `In Washing` &rarr; `Drying` &rarr; `Ironing & Pressing` &rarr; `Ready for Collection` &rarr; `Out for Delivery` &rarr; `Completed`. Includes public self-service tracking without login. |
| **User Roles & Access Control** | **Administrators** (full system control, catalog pricing, analytics, CSV exports), **Staff Members** (intake, workflow status, payment receipting), and **Customers** (online booking, order tracking). |
| **Management Reporting** | Executive dashboard, revenue tracking, order volume breakdown, popular services, payment channel distribution, debtors aging ledger, and CSV export. |

---

## 🚀 Quick Start Guide

### 1. Prerequisites
Ensure Python 3.9+ is installed on your system.

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run the Application
```bash
python app.py
```
Open your web browser and navigate to:
```
http://127.0.0.1:5000
```

---

## 🔑 Demo User Accounts (Pre-configured)

You can use the **1-Click Quick Login** buttons on the login page or enter the credentials below:

| Role | Username | Password | Full Name | Access Level |
|---|---|---|---|---|
| **Administrator** | `admin` | `admin123` | Thando Ncube | Full system administration, services & pricing, business settings, financial reports, CSV exports. |
| **Staff Member** | `staff` | `staff123` | Bwalya Chanda | Order registration, status progression, customer creation, payment receipting, garment tag printing. |
| **Customer** | `customer` | `customer123` | Mwamba Phiri | Order history tracking, online service requests, invoice download. |

---

## 🛠️ System Architecture & Features

### 1. Public & Customer Features
- **Homepage (`/`)**: Overview of Wash Zambia services in Lusaka, pricing per kilogram and piece, and instant order tracking search bar.
- **Order Tracking Portal (`/track`)**: Customers can enter their tracking number (e.g. `WZ-2026-1001`) to view live garment processing status, step-by-step progress timeline, and payment records without logging in.
- **Online Service Booking (`/request-service`)**: Customers across Lusaka (Kabulonga, Woodlands, Rhodes Park, Roma, Olympia, CBD) can schedule laundry pickup directly online.
- **Customer Registration & Portal (`/register`, `/dashboard`)**: Customers can manage their profile, view unpaid balances, and see lifetime laundry spend.

### 2. Operational & Staff Features
- **Intake & Order Creation (`/orders/new`)**:
  - Existing customer selection or quick inline customer creation
  - Dynamic line-item builder with bulk laundry (per kg), garments (per piece), dry cleaning (per set), traditional Chitenge care, and footwear
  - Real-time Zambian Kwacha calculation with subtotal, Express surcharge (+K50), delivery fee (+K25), and discounts
  - Optional drop-off deposit collection with instant receipt generation
- **Garment Processing & Status Transition (`/orders/<id>`)**:
  - Step-by-step visual tracker
  - Stage update dropdown with audit logging and change notes
  - Balance settlement modal
- **Printable Garment & Laundry Bag Tags (`/orders/<id>/tags`)**:
  - Dotted-line printable garment tickets with order number, barcode styling, customer name, and fabric care instructions.
- **Printable Official Invoice & Receipt (`/orders/<id>/invoice`)**:
  - Clean branded receipt featuring official MTN MoMo & Airtel merchant numbers, Lusaka facility address, itemized breakdown, and "PAID IN FULL" watermark upon settlement.

### 3. Management & Business Intelligence
- **Payments & Receipts Ledger (`/payments`)**:
  - Audit trail of all transactions with receipt number, MoMo reference, and cashier identification.
  - Channel distribution (MTN MoMo, Airtel Money, Zamtel, Cash, POS).
- **Service & Tariffs Catalog (`/services`)**:
  - Add, edit, or deactivate services, modify prices in ZMW, set estimated turnaround times.
- **Reports & Analytics (`/reports`)**:
  - Executive financial summary
  - Debtors ledger tracking all customers with outstanding balances
  - Top revenue-generating laundry services
  - One-click CSV exports for Orders, Payments, and Debtors.
- **System Settings (`/settings`)**:
  - Lusaka facility address, contact numbers, store hours, and MoMo merchant pay codes.

---

## 🗄️ Database Structure (`wash_zambia.db`)

- `users`: User authentication, credentials, and access roles (`admin`, `staff`, `customer`).
- `customers`: Customer directory, unique codes (`CUST-001`), phone numbers, Lusaka addresses, preferences.
- `services`: Laundry categories, unit types (`kg`, `piece`, `set`, `pair`), prices in ZMW, turnaround times.
- `orders`: Order number (`WZ-2026-1001`), customer ID, status, payment status, fees, totals, instructions.
- `order_items`: Line items linked to orders with quantities, unit prices, and garment notes.
- `payments`: Official receipts (`RCP-2026-0001`), amounts in ZMW, payment methods, transaction references.
- `order_tracking_logs`: Timestamped audit trail tracking every lifecycle transition and operator notes.
- `system_settings`: Key-value configuration for business details and MoMo merchant codes.

---

## 🇿🇲 Localized for Zambia
- **Currency**: Zambian Kwacha (`ZMW`, formatted as `K`).
- **Payment Methods**: MTN Mobile Money, Airtel Money, Zamtel Kwacha, Cash, POS Cards.
- **Geographic Coverage**: Lusaka central facility (Plot 104, Rhodespark, Lusaka) with quick presets for Lusaka neighborhoods (Kabulonga, Woodlands, Rhodespark, Roma Park, Olympia, etc.).
- **Specialized Services**: Traditional Chitenge attire care, executive suit dry cleaning, bulk laundry per kilogram, and bedding/duvets.
