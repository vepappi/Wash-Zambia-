"""Generate a clean Black & White 4-Tier System Architecture Diagram for Wash Zambia CLMS."""
import os
import subprocess

ARTIFACT_DIR = r"C:\Users\THANDO NCUBE\.gemini\antigravity\brain\b58a7784-052b-42d2-84a3-ff3b82a49e4e"
SVG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_architecture.svg")
HTML_PATH = os.path.join(ARTIFACT_DIR, "scratch", "arch_render.html")
PNG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_architecture.png")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

W = 1660
H = 1220


def draw_layer_box(x, y, w, h, title):
    return "\n".join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" stroke="#000000" stroke-width="2.2" stroke-dasharray="8 5"/>',
        f'<rect x="{x + 18}" y="{y - 14}" width="{len(title) * 9.5 + 24}" height="26" rx="4" fill="#ffffff" stroke="#000000" stroke-width="1.6"/>',
        f'<text x="{x + 30}" y="{y + 4}" font-size="14" font-weight="800" fill="#000000" letter-spacing="0.4">{title}</text>',
    ])


def draw_box(cx, cy, w, h, title, lines, dashed=False):
    x, y = cx - w / 2, cy - h / 2
    dash = ' stroke-dasharray="6 4"' if dashed else ''
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#ffffff" stroke="#000000" stroke-width="2"{dash}/>']
    # Header bar
    hdr_h = 30
    out.append(f'<line x1="{x}" y1="{y + hdr_h}" x2="{x + w}" y2="{y + hdr_h}" stroke="#000000" stroke-width="1.4"/>')
    out.append(f'<text x="{cx}" y="{y + 20}" text-anchor="middle" font-size="14.5" font-weight="800" fill="#000000">{title.replace("&", "&amp;")}</text>')
    body_cy = y + hdr_h + (h - hdr_h) / 2
    start_y = body_cy - (len(lines) - 1) * 9 + 4
    for i, ln in enumerate(lines):
        out.append(f'<text x="{cx}" y="{start_y + i * 18}" text-anchor="middle" font-size="12.5" font-weight="500" fill="#111827">{ln.replace("&", "&amp;")}</text>')
    return "\n".join(out)


def draw_cylinder(cx, cy, w, h, title, lines):
    x, y = cx - w / 2, cy - h / 2
    ry = 14
    out = [
        f'<path d="M {x} {y + ry} L {x} {y + h - ry} A {w/2} {ry} 0 0 0 {x + w} {y + h - ry} L {x + w} {y + ry} Z" fill="#ffffff" stroke="#000000" stroke-width="2.2"/>',
        f'<ellipse cx="{cx}" cy="{y + ry}" rx="{w/2}" ry="{ry}" fill="#ffffff" stroke="#000000" stroke-width="2.2"/>',
        f'<text x="{cx}" y="{y + 44}" text-anchor="middle" font-size="14.5" font-weight="800" fill="#000000">{title.replace("&", "&amp;")}</text>',
    ]
    start_y = y + 66
    for i, ln in enumerate(lines):
        out.append(f'<text x="{cx}" y="{start_y + i * 17}" text-anchor="middle" font-size="12" font-weight="500" fill="#111827">{ln.replace("&", "&amp;")}</text>')
    return "\n".join(out)


def draw_arrow(pts, label="", lx=0, ly=0, anchor="middle", bidir=False):
    p_str = " ".join(f"{x},{y}" for x, y in pts)
    start_attr = ' marker-start="url(#arrow)"' if bidir else ''
    out = [f'<polyline points="{p_str}" fill="none" stroke="#000000" stroke-width="1.8"{start_attr} marker-end="url(#arrow)" stroke-linejoin="round"/>']
    if label:
        safe = label.replace("&", "&amp;")
        out.append(
            f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" font-size="12" font-weight="700" '
            f'fill="#000000" stroke="#ffffff" stroke-width="5" paint-order="stroke">{safe}</text>'
        )
    return "\n".join(out)


def build_svg():
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Segoe UI, Arial, sans-serif">',
        '<defs>',
        '  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto-start-reverse">',
        '    <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#000000"/>',
        '  </marker>',
        '</defs>',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
        '<text x="830" y="42" text-anchor="middle" font-size="26" font-weight="800" fill="#000000">WASH ZAMBIA CLMS – SYSTEM ARCHITECTURE DIAGRAM</text>',
        '<line x1="430" y1="54" x2="1230" y2="54" stroke="#000000" stroke-width="2.2"/>',
    ]

    # Layer Containers
    parts.append(draw_layer_box(50, 92, 1140, 150, "1. CLIENT & PRESENTATION LAYER (WEB BROWSER)"))
    parts.append(draw_layer_box(50, 292, 1140, 235, "2. WEB FRONTEND & ASSETS (JINJA2 + CLIENT VALIDATION)"))
    parts.append(draw_layer_box(50, 577, 1140, 265, "3. APPLICATION & BUSINESS LOGIC LAYER (PYTHON / FLASK)"))
    parts.append(draw_layer_box(50, 892, 1140, 275, "4. DATA ACCESS & PERSISTENCE LAYER (SQLITE)"))
    parts.append(draw_layer_box(1235, 292, 375, 875, "EXTERNAL SERVICES & GATEWAYS"))

    # --- Tier 1: Users / Browsers ---
    parts.append(draw_box(250, 170, 310, 96, "Customer Browser", [
        "Public Site, Registration & OTP",
        "Pickup Booking, Live Tracking",
        "Online MoMo Pay & Receipt Download",
    ]))
    parts.append(draw_box(620, 170, 310, 96, "Laundry Staff Browser", [
        "Walk-in Intake & Order Creation",
        "6-Stage Processing Updates",
        "Garment Tags & Counter Payments",
    ]))
    parts.append(draw_box(990, 170, 310, 96, "Administrator Browser", [
        "Service Tariffs & Catalog (ZMW)",
        "Reports, Debtors & CSV Exports",
        "MoMo Lines, Email & User Settings",
    ]))

    # --- Tier 2: Jinja2 & Client Validation ---
    parts.append(draw_box(260, 412, 330, 148, "Jinja2 HTML Templates (28 Views)", [
        "base.html, index.html, dashboard.html",
        "register.html, request_service.html, track.html",
        "orders/create.html, pay.html, invoice.html",
        "customers/*, services/*, reports/*, settings.html",
    ]))
    parts.append(draw_box(640, 412, 310, 148, "Client Validation & Scripts", [
        "static/js/main.js (WashValidators)",
        "Strict Carrier Prefix Check (097/096/095)",
        "Card Online Status: In Progress",
        "static/css/style.css (Themes & Print)",
    ]))
    parts.append(draw_box(990, 412, 300, 148, "Browser Libraries (CDN)", [
        "Tailwind CSS (Responsive UI)",
        "FontAwesome Icons",
        "Chart.js (Analytics Charts)",
        "html2pdf.js (PDF Receipt Export)",
    ]))

    # --- Tier 3: Flask Application Layer ---
    parts.append(draw_box(240, 712, 300, 175, "Flask Controller & Auth (app.py)", [
        "HTTP Routing & Session Management",
        "Role Guards: @login_required,",
        "@staff_required, @admin_required",
        "Receipt Guard (Blocked if Paid <= 0)",
        "CSV Report Streaming",
    ]))
    parts.append(draw_box(590, 712, 300, 175, "Input & Payment Validator", [
        "validators.py (Server Enforcement)",
        "Airtel (097/077) | MTN (096/076)",
        "Zamtel (095/075) | Card In Progress",
        "Names, Emails, Amounts, Dates",
        "Rejects All Non-Requirements",
    ]))
    parts.append(draw_box(950, 712, 330, 175, "Messaging Dispatcher (messaging.py)", [
        "6-Digit Registration OTP (WZ-XXXXXX)",
        "One-Time Password Recovery Keys",
        "Brevo API & SMTP Provider Routing",
        "Test Email Verification",
        "Audit Logging to File",
    ]))

    # --- Tier 4: Data Layer ---
    parts.append(draw_box(260, 1032, 320, 165, "Data Access & Business Logic", [
        "models.py",
        "Order Totals, Balances & Statuses",
        "Sequential Codes (CUST / WZ / RCP)",
        "6-Stage Tracking Timeline Logs",
        "Dashboard & Debtors Aggregation",
    ]))
    parts.append(draw_cylinder(670, 1032, 340, 180, "wash_zambia.db (SQLite)", [
        "database.py (Connection & Schema)",
        "users, customers, services",
        "orders, order_items, payments",
        "order_tracking_logs, login_keys",
        "system_settings (SHA-256 Auth)",
    ]))
    parts.append(draw_box(1020, 1032, 240, 140, "Server Logs & Files", [
        "logs/message_dispatch.log",
        "static/images/ (Assets)",
        "run.py (Port 5000 Server)",
    ]))

    # --- External Gateways ---
    parts.append(draw_box(1422, 412, 290, 145, "CDN Asset Providers", [
        "cdn.tailwindcss.com",
        "cdnjs.cloudflare.com",
        "cdn.jsdelivr.net",
    ], dashed=True))
    parts.append(draw_box(1422, 712, 290, 165, "Email Gateway", [
        "Brevo Transactional Email API",
        "(https://api.brevo.com/v3)",
        "or Gmail / Custom SMTP",
        "Delivers OTP & Recovery Keys",
    ], dashed=True))
    parts.append(draw_box(1422, 1032, 290, 175, "Zambian Payment Channels", [
        "Airtel Money (097 / 077)",
        "MTN Mobile Money (096 / 076)",
        "Zamtel Kwacha (095 / 075)",
        "Card Gateway: In Progress",
    ], dashed=True))

    # --- Connectors ---
    # Tier 1 -> Tier 2 (HTTP / Render)
    parts.append(draw_arrow([(250, 218), (250, 338)], "HTTPS / Form Submit", 250, 265, bidir=True))
    parts.append(draw_arrow([(620, 218), (620, 338)], "JS Validation", 620, 268, bidir=True))
    parts.append(draw_arrow([(990, 218), (990, 338)], "HTML / Charts / PDF", 990, 268, bidir=True))

    # Tier 2 <-> Tier 3
    parts.append(draw_arrow([(260, 486), (260, 624)], "POST / GET Requests & Templates", 260, 550, bidir=True))
    parts.append(draw_arrow([(425, 412), (475, 412)], "", 0, 0, bidir=True))

    # Tier 3 internal
    parts.append(draw_arrow([(390, 712), (440, 712)], "Validate", 415, 698, bidir=True))
    parts.append(draw_arrow([(740, 712), (785, 712)], "", 0, 0))
    parts.append(draw_arrow([(330, 800), (330, 824), (820, 824), (820, 800)], "Dispatch OTP / Keys", 460, 818))

    # Tier 3 <-> Tier 4
    parts.append(draw_arrow([(240, 800), (240, 950)], "CRUD & Transactions", 240, 862, bidir=True))
    parts.append(draw_arrow([(420, 1032), (500, 1032)], "SQLite SQL", 460, 1018, bidir=True))
    parts.append(draw_arrow([(1020, 800), (1020, 962)], "Append Log", 1020, 932))

    # Tier 2/3/4 <-> External
    parts.append(draw_arrow([(1140, 412), (1277, 412)], "Load CSS/JS", 1210, 398, bidir=True))
    parts.append(draw_arrow([(1115, 712), (1277, 712)], "HTTPS / TLS", 1210, 698, bidir=True))
    parts.append(draw_arrow([(640, 800), (640, 866), (1215, 866), (1215, 1032), (1277, 1032)], "Validated MoMo Settlement", 850, 860, bidir=True))

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    os.makedirs(os.path.dirname(HTML_PATH), exist_ok=True)
    svg = build_svg()
    with open(SVG_PATH, "w", encoding="utf-8") as fh:
        fh.write(svg)
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
html, body {{ margin: 0; padding: 0; background: #ffffff; width: {W}px; height: {H}px; overflow: hidden; }}
</style></head><body>{svg}</body></html>"""
    with open(HTML_PATH, "w", encoding="utf-8") as fh:
        fh.write(html)
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu",
        f"--window-size={W},{H}",
        "--force-device-scale-factor=2",
        f"--screenshot={PNG_PATH}",
        HTML_PATH,
    ], check=True)
    print("Generated:", SVG_PATH)
    print("Rendered:", PNG_PATH)


if __name__ == "__main__":
    main()
