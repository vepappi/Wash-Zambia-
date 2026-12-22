"""Generate clean Black & White DFD Level 0 (Context) and Level 1 diagrams via SVG + Chrome."""
import os
import subprocess

ARTIFACT_DIR = r"C:\Users\THANDO NCUBE\.gemini\antigravity\brain\b58a7784-052b-42d2-84a3-ff3b82a49e4e"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def render_svg_to_png(svg: str, name_base: str, width: int, height: int):
    svg_path = os.path.join(ARTIFACT_DIR, f"{name_base}.svg")
    html_path = os.path.join(ARTIFACT_DIR, "scratch", f"{name_base}_render.html")
    png_path = os.path.join(ARTIFACT_DIR, f"{name_base}.png")
    os.makedirs(os.path.dirname(html_path), exist_ok=True)
    with open(svg_path, "w", encoding="utf-8") as fh:
        fh.write(svg)
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
html, body {{ margin: 0; padding: 0; background: #ffffff; width: {width}px; height: {height}px; overflow: hidden; }}
</style></head><body>{svg}</body></html>"""
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu",
        f"--window-size={width},{height}",
        "--force-device-scale-factor=2",
        f"--screenshot={png_path}",
        html_path,
    ], check=True)
    print("Generated:", svg_path)
    print("Rendered:", png_path)


def svg_header(w: int, h: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Segoe UI, Arial, sans-serif">',
        '<defs>',
        '  <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto-start-reverse">',
        '    <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#000000"/>',
        '  </marker>',
        '</defs>',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="#ffffff"/>',
        f'<text x="{w / 2}" y="46" text-anchor="middle" font-size="25" font-weight="800" fill="#000000">{title}</text>',
    ]


def draw_entity(cx: float, cy: float, w: float, h: float, lines: list[str]) -> str:
    x, y = cx - w / 2, cy - h / 2
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="#000000" stroke-width="2.4"/>']
    start_y = cy - (len(lines) - 1) * 10 + 6
    for i, ln in enumerate(lines):
        safe = ln.replace("&", "&amp;")
        out.append(f'<text x="{cx}" y="{start_y + i * 20}" text-anchor="middle" font-size="16" font-weight="700" fill="#000000">{safe}</text>')
    return "\n".join(out)


def draw_process(cx: float, cy: float, w: float, h: float, num: str, lines: list[str]) -> str:
    """Gane-Sarson black-and-white rounded process box with header divider."""
    x, y = cx - w / 2, cy - h / 2
    hdr_h = 26
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="#ffffff" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{x}" y1="{y + hdr_h}" x2="{x + w}" y2="{y + hdr_h}" stroke="#000000" stroke-width="1.6"/>',
        f'<text x="{cx}" y="{y + 18}" text-anchor="middle" font-size="13.5" font-weight="800" fill="#000000">{num}</text>',
    ]
    body_cy = y + hdr_h + (h - hdr_h) / 2
    start_y = body_cy - (len(lines) - 1) * 10 + 5
    for i, ln in enumerate(lines):
        safe = ln.replace("&", "&amp;")
        out.append(f'<text x="{cx}" y="{start_y + i * 20}" text-anchor="middle" font-size="15" font-weight="700" fill="#000000">{safe}</text>')
    return "\n".join(out)


def draw_datastore(cx: float, cy: float, w: float, h: float, code: str, label: str) -> str:
    """Classic open-right Gane-Sarson black-and-white Data Store."""
    x, y = cx - w / 2, cy - h / 2
    code_w = 48
    safe = label.replace("&", "&amp;")
    return "\n".join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="none"/>',
        f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{x}" y1="{y + h}" x2="{x + w}" y2="{y + h}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + h}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{x + code_w}" y1="{y}" x2="{x + code_w}" y2="{y + h}" stroke="#000000" stroke-width="1.8"/>',
        f'<text x="{x + code_w / 2}" y="{cy + 5}" text-anchor="middle" font-size="14" font-weight="800" fill="#000000">{code}</text>',
        f'<text x="{x + code_w + 14}" y="{cy + 5}" text-anchor="start" font-size="14.5" font-weight="700" fill="#000000">{safe}</text>',
    ])


def draw_arrow(pts: list[tuple[float, float]], label_lines: list[str], lx: float, ly: float, anchor="middle"):
    p_str = " ".join(f"{x},{y}" for x, y in pts)
    out = [f'<polyline points="{p_str}" fill="none" stroke="#000000" stroke-width="1.8" marker-end="url(#arrow)" stroke-linejoin="round"/>']
    for i, ln in enumerate(label_lines):
        safe = ln.replace("&", "&amp;")
        out.append(
            f'<text x="{lx}" y="{ly + i * 16}" text-anchor="{anchor}" font-size="13" font-weight="600" '
            f'fill="#000000" stroke="#ffffff" stroke-width="5" paint-order="stroke">{safe}</text>'
        )
    return "\n".join(out)


def build_dfd_level0():
    W, H = 1600, 960
    parts = svg_header(W, H, "Wash Zambia CLMS – Context Diagram (Level 0 DFD)")

    # Central Process
    parts.append(draw_process(800, 440, 320, 150, "0.0", [
        "Wash Zambia",
        "Computerised Laundry",
        "Management System",
    ]))

    # External Entities (5 clean non-overlapping positions)
    parts.append(draw_entity(190, 220, 210, 74, ["Customer"]))
    parts.append(draw_entity(190, 660, 210, 74, ["Laundry Staff"]))
    parts.append(draw_entity(1410, 220, 210, 74, ["Administrator"]))
    parts.append(draw_entity(1410, 660, 230, 80, ["Email Gateway", "(Brevo API / SMTP)"]))
    parts.append(draw_entity(800, 845, 310, 80, ["Mobile Money Networks", "(Airtel / MTN / Zamtel)"]))

    # Customer <-> System
    parts.append(draw_arrow(
        [(295, 200), (680, 200), (680, 365)],
        ["Registration, Pickup Request,", "Tracking Query, Online Payment"],
        490, 174
    ))
    parts.append(draw_arrow(
        [(640, 405), (190, 405), (190, 257)],
        ["OTP, Order Status, Invoice,", "Official Receipt (if Paid > 0)"],
        420, 385
    ))

    # Laundry Staff <-> System
    parts.append(draw_arrow(
        [(295, 640), (640, 640), (640, 480)],
        ["Customer Intake, Walk-in Orders,", "Stage Updates, Counter Payments"],
        460, 616
    ))
    parts.append(draw_arrow(
        [(690, 515), (690, 690), (295, 690)],
        ["Order Tickets, Garment Tags,", "Payment Receipts"],
        495, 712
    ))

    # Administrator <-> System
    parts.append(draw_arrow(
        [(1305, 200), (920, 200), (920, 365)],
        ["Service Tariffs, MoMo Config,", "Staff Accounts, Report Requests"],
        1115, 174
    ))
    parts.append(draw_arrow(
        [(960, 405), (1410, 405), (1410, 257)],
        ["Financial Analytics,", "Debtors Ledger & CSV Exports"],
        1185, 385
    ))

    # System <-> Email Gateway
    parts.append(draw_arrow(
        [(960, 475), (1410, 475), (1410, 620)],
        ["OTP Codes & Recovery Keys"],
        1185, 458
    ))
    parts.append(draw_arrow(
        [(1305, 660), (915, 660), (915, 515)],
        ["Delivery Status / Confirmation"],
        1115, 682
    ))

    # System <-> Mobile Money Networks
    parts.append(draw_arrow(
        [(745, 515), (745, 805)],
        ["Validated Carrier Payment", "(097/077, 096/076, 095/075)"],
        732, 745, anchor="end"
    ))
    parts.append(draw_arrow(
        [(855, 805), (855, 515)],
        ["Transaction Ref &", "Settlement Status"],
        868, 745, anchor="start"
    ))

    parts.append("</svg>")
    return "\n".join(parts)


def build_dfd_level1():
    W, H = 1940, 1300
    parts = svg_header(W, H, "Wash Zambia CLMS – Level 1 Data Flow Diagram")

    # Column 1: External Entities (placed cleanly so Customer outer lines run in x=25..95 left of Staff)
    parts.append(draw_entity(210, 185, 200, 68, ["Customer"]))
    parts.append(draw_entity(255, 640, 195, 68, ["Laundry Staff"]))
    parts.append(draw_entity(210, 1140, 200, 68, ["Administrator"]))

    # External Gateways (right side)
    parts.append(draw_entity(1745, 185, 225, 74, ["Email Gateway", "(Brevo / SMTP)"]))
    parts.append(draw_entity(1745, 965, 240, 76, ["Mobile Money Networks", "(Airtel / MTN / Zamtel)"]))

    # Column 2: Core Processes (x = 740)
    procs = [
        (740, 185, 260, 96, "1.0", ["Auth, OTP &", "Account Recovery"]),
        (740, 380, 260, 96, "2.0", ["Customer Profile", "Management"]),
        (740, 575, 260, 96, "3.0", ["Order Intake &", "Pickup Booking"]),
        (740, 770, 260, 96, "4.0", ["Garment Lifecycle", "& Status Tracking"]),
        (740, 965, 260, 96, "5.0", ["Validation, Payment", "& Receipting"]),
        (740, 1160, 260, 96, "6.0", ["Catalog, Settings", "& Reporting"]),
    ]
    for cx, cy, pw, ph, num, lines in procs:
        parts.append(draw_process(cx, cy, pw, ph, num, lines))

    # Column 3: Data Stores (x = 1320)
    stores = [
        (1320, 185, 270, 56, "D1", "users & login_keys"),
        (1320, 380, 270, 56, "D2", "customers"),
        (1320, 550, 270, 56, "D3", "services"),
        (1320, 690, 270, 56, "D4", "orders & order_items"),
        (1320, 825, 270, 56, "D5", "order_tracking_logs"),
        (1320, 965, 270, 56, "D6", "payments"),
        (1320, 1160, 270, 56, "D7", "system_settings"),
    ]
    for cx, cy, sw, sh, code, lbl in stores:
        parts.append(draw_datastore(cx, cy, sw, sh, code, lbl))

    # --- Entity -> Process flows ---
    # Customer <-> 1.0 Auth
    parts.append(draw_arrow([(310, 170), (610, 170)], ["Credentials, OTP, Reset Request"], 460, 156))
    parts.append(draw_arrow([(610, 200), (310, 200)], ["Session & Recovery Status"], 460, 220))

    # Customer -> 3.0 Order Intake (above Staff)
    parts.append(draw_arrow([(275, 219), (275, 550), (610, 550)], ["Pickup Request & Services"], 445, 537))

    # Customer <-> 4.0 Tracking (routed cleanly left of Staff in x=75..110)
    parts.append(draw_arrow([(145, 219), (145, 505), (95, 505), (95, 745), (610, 745)], ["Order Number"], 460, 732))
    parts.append(draw_arrow([(610, 780), (70, 780), (70, 219)], ["Live 6-Stage Status"], 460, 798))

    # Customer <-> 5.0 Payment (outer left corridor x=40)
    parts.append(draw_arrow([(115, 219), (115, 480), (42, 480), (42, 932), (610, 932)], ["Amount + Carrier Phone"], 480, 920))
    parts.append(draw_arrow([(610, 990), (18, 990), (18, 185), (110, 185)], ["Receipt (if Paid > 0)"], 480, 1008))

    # Laundry Staff -> 2.0, 3.0, 4.0, 5.0 (strictly right of Staff box x >= 352)
    parts.append(draw_arrow([(352, 616), (385, 616), (385, 380), (610, 380)], ["Create / Edit Customer"], 495, 367))
    parts.append(draw_arrow([(352, 632), (430, 632), (430, 595), (610, 595)], ["Walk-in Order & Tags"], 515, 613))
    parts.append(draw_arrow([(352, 650), (430, 650), (430, 762), (610, 762)], ["Stage Update & Note"], 515, 702))
    parts.append(draw_arrow([(352, 668), (385, 668), (385, 962), (610, 962)], ["Counter Payment & Ref"], 495, 952))

    # Administrator <-> 6.0
    parts.append(draw_arrow([(310, 1135), (610, 1135)], ["Tariffs, MoMo Config, CSV Request"], 460, 1122))
    parts.append(draw_arrow([(610, 1175), (310, 1175)], ["Dashboards, Debtors & CSV"], 460, 1195))

    # --- Process <-> Data Store flows ---
    # 1.0 <-> D1 & Email
    parts.append(draw_arrow([(870, 175), (1185, 175)], ["Read / Write User & Key"], 1028, 162))
    parts.append(draw_arrow([(1185, 200), (870, 200)], ["Auth Result"], 1028, 218))
    parts.append(draw_arrow([(870, 142), (1495, 142), (1495, 185), (1632, 185)], ["OTP / Login Key"], 1330, 128))

    # 2.0 <-> D2
    parts.append(draw_arrow([(870, 370), (1185, 370)], ["Save / Update Profile"], 1028, 357))
    parts.append(draw_arrow([(1185, 395), (870, 395)], ["Customer Record"], 1028, 413))

    # 3.0 <-> D3, D4, D5
    parts.append(draw_arrow([(1185, 545), (870, 545)], ["Active Service Rates"], 1028, 532))
    parts.append(draw_arrow([(870, 575), (1095, 575), (1095, 678), (1185, 678)], ["Create Order & Items"], 980, 565))
    parts.append(draw_arrow([(870, 600), (1040, 600), (1040, 815), (1185, 815)], ["Initial Pending Log"], 955, 665))

    # 4.0 <-> D4, D5
    parts.append(draw_arrow([(870, 755), (1135, 755), (1135, 705), (1185, 705)], ["Update Status"], 955, 745))
    parts.append(draw_arrow([(870, 785), (1110, 785), (1110, 838), (1185, 838)], ["Append / Read Logs"], 960, 803))

    # 5.0 <-> D4, D6, Mobile Money
    parts.append(draw_arrow([(1185, 718), (975, 718), (975, 935), (870, 935)], ["Balance Due"], 925, 885))
    parts.append(draw_arrow([(870, 965), (1185, 965)], ["Record Receipt (RCP)"], 1028, 952))
    parts.append(draw_arrow([(870, 995), (1495, 995), (1495, 952), (1625, 952)], ["Carrier Push Request"], 1330, 1015))
    parts.append(draw_arrow([(1625, 978), (1525, 978), (1525, 1025), (870, 1025)], ["Tx Ref Confirmation"], 1330, 1045))

    # 6.0 <-> D3, D6, D7 (route D3 cleanly along x=1510 right of stores, or x=1010? Wait: x=1545 is completely empty!)
    parts.append(draw_arrow([(870, 1130), (1545, 1130), (1545, 550), (1455, 550)], ["Update Services"], 1330, 1116))
    parts.append(draw_arrow([(870, 1160), (1185, 1160)], ["Read / Save Settings"], 1028, 1148))
    parts.append(draw_arrow([(1185, 980), (1075, 980), (1075, 1105), (870, 1105)], ["Revenue & Order Totals"], 970, 1093))

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    render_svg_to_png(build_dfd_level0(), "wash_zambia_dfd_level0", 1600, 960)
    render_svg_to_png(build_dfd_level1(), "wash_zambia_dfd_level1", 1940, 1300)


if __name__ == "__main__":
    main()
