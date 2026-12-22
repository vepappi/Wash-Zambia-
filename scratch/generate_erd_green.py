"""Generate a green Chen-notation ERD with ZERO crossing lines and render to PNG."""
import os
import subprocess

ARTIFACT_DIR = r"C:\Users\THANDO NCUBE\.gemini\antigravity\brain\b58a7784-052b-42d2-84a3-ff3b82a49e4e"
SVG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_erd.svg")
HTML_PATH = os.path.join(ARTIFACT_DIR, "scratch", "erd_green_render.html")
PNG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_erd.png")

WIDTH = 1920
HEIGHT = 1280

# Planar layout:
# Left-middle: USERS
# Center column: CUSTOMERS (top), ORDERS (middle), PAYMENTS (bottom)
# Right column: SERVICES (top), ORDER_ITEMS (middle), ORDER_TRACKING_LOGS (bottom)
ENTITIES = {
    "Users": (360, 620, 180, 62, "USERS"),
    "Customers": (980, 260, 200, 62, "CUSTOMERS"),
    "Orders": (980, 620, 195, 64, "ORDERS"),
    "Payments": (980, 1000, 200, 62, "PAYMENTS"),
    "Services": (1580, 260, 185, 62, "SERVICES"),
    "Order_Items": (1580, 620, 205, 62, "ORDER_ITEMS"),
    "Order_Tracking_Logs": (1540, 1000, 268, 62, "ORDER_TRACKING_LOGS"),
}

# Every attribute oval stays strictly inside its entity's own quadrant/sector,
# never touching the far-left corridor (x < 120) or any orthogonal relationship path!
ATTRIBUTES = [
    # Users (cx=360, cy=620) - ovals placed directly above-left/above-right & below-left/below-right (x: 175..545)
    ("Users", 215, 485, 58, 22, "User_ID", True),
    ("Users", 435, 475, 64, 22, "Username", False),
    ("Users", 515, 535, 64, 22, "Full_Name", False),
    ("Users", 185, 560, 52, 22, "Email", False),
    ("Users", 185, 680, 54, 22, "Phone", False),
    ("Users", 225, 755, 62, 22, "Password", False),
    ("Users", 460, 745, 50, 22, "Role", False),

    # Customers (cx=980, cy=260) - ovals placed above & right-top (y: 105..200)
    ("Customers", 820, 145, 72, 23, "Customer_ID", True),
    ("Customers", 980, 120, 82, 23, "Customer_Code", False),
    ("Customers", 1140, 145, 66, 23, "Full_Name", False),
    ("Customers", 1225, 215, 56, 22, "Phone", False),
    ("Customers", 1235, 275, 54, 22, "Email", False),
    ("Customers", 1210, 340, 62, 22, "Address", False),
    ("Customers", 1110, 385, 50, 21, "City", False),

    # Services (cx=1580, cy=260) - ovals placed above & right
    ("Services", 1455, 130, 68, 23, "Service_ID", True),
    ("Services", 1600, 115, 56, 22, "Name", False),
    ("Services", 1745, 148, 64, 23, "Category", False),
    ("Services", 1795, 222, 64, 23, "Unit_Type", False),
    ("Services", 1795, 295, 70, 23, "Price_ZMW", False),
    ("Services", 1740, 368, 84, 23, "Estimated_Hours", False),
    ("Services", 1455, 385, 60, 22, "Is_Active", False),

    # Orders (cx=980, cy=620) - ovals placed in four clean diagonal corners around Orders
    ("Orders", 750, 502, 64, 22, "Order_ID", True),
    ("Orders", 705, 558, 76, 22, "Order_Number", False),
    ("Orders", 705, 672, 68, 22, "Order_Date", False),
    ("Orders", 735, 732, 64, 22, "Due_Date", False),
    ("Orders", 815, 790, 72, 22, "Service_Type", False),
    ("Orders", 1160, 495, 76, 22, "Delivery_Type", False),
    ("Orders", 1235, 555, 56, 22, "Status", False),
    ("Orders", 1245, 685, 82, 22, "Payment_Status", False),
    ("Orders", 1220, 750, 76, 22, "Total_Amount", False),
    ("Orders", 1135, 805, 72, 22, "Paid_Amount", False),

    # Order_Items (cx=1580, cy=620) - ovals placed to the right
    ("Order_Items", 1755, 505, 62, 23, "Item_ID", True),
    ("Order_Items", 1795, 578, 68, 23, "Item_Name", False),
    ("Order_Items", 1800, 652, 62, 23, "Quantity", False),
    ("Order_Items", 1770, 725, 66, 23, "Unit_Price", False),
    ("Order_Items", 1605, 760, 70, 23, "Total_Price", False),

    # Payments (cx=980, cy=1000) - ovals placed strictly below Payments (y: 1100..1185)
    ("Payments", 720, 1110, 72, 23, "Payment_ID", True),
    ("Payments", 845, 1175, 84, 23, "Receipt_Number", False),
    ("Payments", 1020, 1175, 76, 23, "Amount_ZMW", False),
    ("Payments", 1175, 1130, 84, 23, "Payment_Method", False),
    ("Payments", 1225, 1055, 84, 23, "Transaction_Ref", False),
    ("Payments", 1190, 940, 74, 23, "Payment_Date", False),

    # Order_Tracking_Logs (cx=1540, cy=1000) - ovals placed bottom & right
    ("Order_Tracking_Logs", 1370, 1125, 58, 23, "Log_ID", True),
    ("Order_Tracking_Logs", 1525, 1160, 66, 23, "Old_Status", False),
    ("Order_Tracking_Logs", 1685, 1150, 68, 23, "New_Status", False),
    ("Order_Tracking_Logs", 1805, 1085, 74, 23, "Change_Note", False),
    ("Order_Tracking_Logs", 1805, 995, 66, 23, "Created_At", False),
]


def rect_edge_point(cx, cy, w, h, tx, ty):
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    scale_x = (w / 2.0) / abs(dx) if dx != 0 else 1e9
    scale_y = (h / 2.0) / abs(dy) if dy != 0 else 1e9
    s = min(scale_x, scale_y)
    return cx + dx * s, cy + dy * s


def ellipse_edge_point(cx, cy, rx, ry, tx, ty):
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    t = 1.0 / ((dx / rx) ** 2 + (dy / ry) ** 2) ** 0.5
    return cx + dx * t, cy + dy * t


def diamond(cx, cy, dw, dh, label_lines):
    pts = f"{cx},{cy - dh/2} {cx + dw/2},{cy} {cx},{cy + dh/2} {cx - dw/2},{cy}"
    if len(label_lines) == 1:
        text_svg = f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" font-size="15" font-weight="700" fill="#000000">{label_lines[0]}</text>'
    else:
        text_svg = (
            f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-size="14" font-weight="700" fill="#000000">{label_lines[0]}</text>'
            f'<text x="{cx}" y="{cy + 14}" text-anchor="middle" font-size="14" font-weight="700" fill="#000000">{label_lines[1]}</text>'
        )
    return f'<polygon points="{pts}" fill="#ffffff" stroke="#000000" stroke-width="2"/>\n{text_svg}'


def build_svg():
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        '<text x="960" y="50" text-anchor="middle" font-size="27" font-weight="800" fill="#000000" letter-spacing="0.4">WASH ZAMBIA – ENTITY RELATIONSHIP DIAGRAM</text>',
        '<line x1="590" y1="64" x2="1330" y2="64" stroke="#000000" stroke-width="2.5"/>',
    ]

    # Completely planar, non-crossing relationship lines:
    rel_lines = [
        # 1. USERS (1) -- LINKS_TO -- (1) CUSTOMERS (inner top-left)
        [(360, 589), (360, 275), (880, 275)],
        # 2. USERS (1) -- CREATES -- (M) ORDERS (horizontal center)
        [(450, 620), (882, 620)],
        # 3. USERS (1) -- RECORDS -- (M) PAYMENTS (inner bottom-left)
        [(360, 651), (360, 985), (880, 985)],
        # 4. CUSTOMERS (1) -- MAKES -- (M) PAYMENTS (far-left outer loop: ZERO crossings!)
        [(880, 240), (75, 240), (75, 1020), (880, 1020)],
        # 5. CUSTOMERS (1) -- PLACES -- (M) ORDERS (vertical center)
        [(980, 291), (980, 588)],
        # 6. ORDERS (1) -- SETTLED_BY -- (M) PAYMENTS (vertical center)
        [(980, 652), (980, 969)],
        # 7. ORDERS (1) -- CONTAINS -- (M) ORDER_ITEMS (horizontal right)
        [(1078, 620), (1477, 620)],
        # 8. SERVICES (1) -- DEFINES_RATE -- (M) ORDER_ITEMS (vertical right)
        [(1580, 291), (1580, 589)],
        # 9. ORDERS (1) -- HAS_HISTORY -- (M) ORDER_TRACKING_LOGS (bottom-right)
        [(1035, 652), (1035, 860), (1485, 860), (1485, 969)],
    ]
    for pts in rel_lines:
        p_str = " ".join(f"{x},{y}" for x, y in pts)
        parts.append(f'<polyline points="{p_str}" fill="none" stroke="#000000" stroke-width="2" stroke-linejoin="round"/>')

    # Attribute lines & ovals
    for ent_key, ax, ay, rx, ry, label, is_pk in ATTRIBUTES:
        ecx, ecy, ew, eh, _ = ENTITIES[ent_key]
        sx, sy = rect_edge_point(ecx, ecy, ew, eh, ax, ay)
        ex, ey = ellipse_edge_point(ax, ay, rx, ry, ecx, ecy)
        parts.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#000000" stroke-width="1.6"/>')

    for ent_key, ax, ay, rx, ry, label, is_pk in ATTRIBUTES:
        parts.append(
            f'<ellipse cx="{ax}" cy="{ay}" rx="{rx}" ry="{ry}" fill="#ffffff" stroke="#000000" stroke-width="1.8"/>'
        )
        deco = ' text-decoration="underline"' if is_pk else ''
        weight = '700' if is_pk else '600'
        parts.append(
            f'<text x="{ax}" y="{ay + 5}" text-anchor="middle" font-size="13.5" font-weight="{weight}" fill="#000000"{deco}>{label}</text>'
        )

    # Relationship Diamonds
    diamonds = [
        (615, 275, 136, 74, ["LINKS_TO"]),
        (640, 620, 132, 74, ["CREATES"]),
        (615, 985, 132, 74, ["RECORDS"]),
        (75, 620, 120, 74, ["MAKES"]),
        (980, 440, 130, 74, ["PLACES"]),
        (980, 815, 140, 74, ["SETTLED_BY"]),
        (1320, 620, 134, 74, ["CONTAINS"]),
        (1580, 440, 144, 78, ["DEFINES", "RATE"]),
        (1275, 860, 144, 76, ["HAS", "HISTORY"]),
    ]
    for dx, dy, dw, dh, lines in diamonds:
        parts.append(diamond(dx, dy, dw, dh, lines))

    # Entity Boxes
    for key, (cx, cy, w, h, label) in ENTITIES.items():
        x = cx - w / 2
        y = cy - h / 2
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="#ffffff" stroke="#000000" stroke-width="2.4"/>'
        )
        parts.append(
            f'<text x="{cx}" y="{cy + 7}" text-anchor="middle" font-size="19" font-weight="800" fill="#000000">{label}</text>'
        )

    # Cardinality Labels (1 and M)
    cardinalities = [
        # LINKS_TO (1:1)
        (342, 575, "1"), (860, 293, "1"),
        # CREATES (1:M)
        (468, 606, "1"), (864, 606, "M"),
        # RECORDS (1:M)
        (342, 675, "1"), (860, 974, "M"),
        # MAKES (1:M)
        (860, 226, "1"), (860, 1042, "M"),
        # PLACES (1:M)
        (996, 316, "1"), (996, 576, "M"),
        # SETTLED_BY (1:M)
        (962, 678, "1"), (962, 956, "M"),
        # CONTAINS (1:M)
        (1096, 606, "1"), (1458, 606, "M"),
        # DEFINES_RATE (1:M)
        (1596, 316, "1"), (1596, 576, "M"),
        # HAS_HISTORY (1:M)
        (1053, 678, "1"), (1503, 956, "M"),
    ]
    for cx, cy, txt in cardinalities:
        parts.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" font-size="18" font-weight="800" fill="#000000">{txt}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    os.makedirs(os.path.dirname(HTML_PATH), exist_ok=True)
    svg = build_svg()
    with open(SVG_PATH, "w", encoding="utf-8") as fh:
        fh.write(svg)

    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
html, body {{ margin: 0; padding: 0; background: #ffffff; width: {WIDTH}px; height: {HEIGHT}px; overflow: hidden; }}
</style></head><body>{svg}</body></html>"""
    with open(HTML_PATH, "w", encoding="utf-8") as fh:
        fh.write(html)

    chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    subprocess.run([
        chrome,
        "--headless=new",
        "--disable-gpu",
        f"--window-size={WIDTH},{HEIGHT}",
        "--force-device-scale-factor=2",
        f"--screenshot={PNG_PATH}",
        HTML_PATH,
    ], check=True)
    print("Generated:", SVG_PATH)
    print("Rendered:", PNG_PATH)


if __name__ == "__main__":
    main()
