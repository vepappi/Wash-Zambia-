"""Generate a crisp Chen-notation ERD matching the reference style and render to PNG via Chrome."""
import os
import subprocess

ARTIFACT_DIR = r"C:\Users\THANDO NCUBE\.gemini\antigravity\brain\b58a7784-052b-42d2-84a3-ff3b82a49e4e"
SVG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_erd.svg")
HTML_PATH = os.path.join(ARTIFACT_DIR, "scratch", "erd_render.html")
PNG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_erd.png")

WIDTH = 1860
HEIGHT = 1220

# Entity definitions: key -> (cx, cy, w, h, label)
ENTITIES = {
    "Users": (310, 300, 185, 64, "Users"),
    "Customers": (950, 290, 200, 64, "Customers"),
    "Services": (1540, 290, 185, 64, "Services"),
    "Orders": (950, 655, 195, 66, "Orders"),
    "Order_Items": (1540, 655, 205, 64, "Order_Items"),
    "Payments": (385, 965, 200, 64, "Payments"),
    "Order_Tracking_Logs": (1465, 965, 260, 64, "Order_Tracking_Logs"),
}

# Attribute ovals: (entity_key, cx, cy, rx, ry, label, is_pk)
ATTRIBUTES = [
    # Users
    ("Users", 130, 175, 62, 24, "User_ID", True),
    ("Users", 265, 145, 68, 24, "Username", False),
    ("Users", 415, 160, 68, 24, "Full_Name", False),
    ("Users", 95, 250, 56, 23, "Email", False),
    ("Users", 90, 320, 58, 23, "Phone", False),
    ("Users", 115, 395, 66, 24, "Password", False),
    ("Users", 230, 440, 54, 23, "Role", False),

    # Customers
    ("Customers", 785, 145, 76, 24, "Customer_ID", True),
    ("Customers", 950, 130, 84, 24, "Customer_Code", False),
    ("Customers", 1115, 145, 68, 24, "Full_Name", False),
    ("Customers", 1195, 215, 58, 23, "Phone", False),
    ("Customers", 1205, 290, 56, 23, "Email", False),
    ("Customers", 1180, 365, 64, 23, "Address", False),
    ("Customers", 1070, 415, 52, 22, "City", False),

    # Services
    ("Services", 1425, 145, 70, 24, "Service_ID", True),
    ("Services", 1565, 132, 58, 23, "Name", False),
    ("Services", 1705, 168, 66, 24, "Category", False),
    ("Services", 1750, 248, 66, 24, "Unit_Type", False),
    ("Services", 1750, 325, 72, 24, "Price_ZMW", False),
    ("Services", 1695, 402, 86, 24, "Estimated_Hours", False),
    ("Services", 1415, 415, 64, 23, "Is_Active", False),

    # Orders
    ("Orders", 695, 555, 66, 24, "Order_ID", True),
    ("Orders", 660, 622, 80, 24, "Order_Number", False),
    ("Orders", 668, 690, 72, 24, "Order_Date", False),
    ("Orders", 695, 758, 66, 24, "Due_Date", False),
    ("Orders", 775, 818, 76, 24, "Service_Type", False),
    ("Orders", 1140, 520, 78, 24, "Delivery_Type", False),
    ("Orders", 1205, 582, 58, 23, "Status", False),
    ("Orders", 1215, 722, 84, 24, "Payment_Status", False),
    ("Orders", 1170, 792, 78, 24, "Total_Amount", False),
    ("Orders", 1085, 845, 74, 24, "Paid_Amount", False),

    # Order_Items
    ("Order_Items", 1720, 535, 64, 24, "Item_ID", True),
    ("Order_Items", 1750, 608, 70, 24, "Item_Name", False),
    ("Order_Items", 1755, 682, 64, 24, "Quantity", False),
    ("Order_Items", 1730, 755, 68, 24, "Unit_Price", False),
    ("Order_Items", 1565, 795, 72, 24, "Total_Price", False),

    # Payments
    ("Payments", 140, 860, 74, 24, "Payment_ID", True),
    ("Payments", 120, 940, 84, 24, "Receipt_Number", False),
    ("Payments", 145, 1025, 78, 24, "Amount_ZMW", False),
    ("Payments", 265, 1110, 86, 24, "Payment_Method", False),
    ("Payments", 445, 1115, 86, 24, "Transaction_Ref", False),
    ("Payments", 590, 1060, 76, 24, "Payment_Date", False),

    # Order_Tracking_Logs
    ("Order_Tracking_Logs", 1295, 1095, 60, 24, "Log_ID", True),
    ("Order_Tracking_Logs", 1445, 1125, 68, 24, "Old_Status", False),
    ("Order_Tracking_Logs", 1605, 1118, 70, 24, "New_Status", False),
    ("Order_Tracking_Logs", 1740, 1052, 76, 24, "Change_Note", False),
    ("Order_Tracking_Logs", 1745, 965, 68, 24, "Created_At", False),
]


def rect_edge_point(cx, cy, w, h, tx, ty):
    """Find intersection point on rectangle border toward target (tx, ty)."""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    scale_x = (w / 2.0) / abs(dx) if dx != 0 else 1e9
    scale_y = (h / 2.0) / abs(dy) if dy != 0 else 1e9
    s = min(scale_x, scale_y)
    return cx + dx * s, cy + dy * s


def ellipse_edge_point(cx, cy, rx, ry, tx, ty):
    """Find intersection point on ellipse border toward target (tx, ty)."""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    t = 1.0 / ((dx / rx) ** 2 + (dy / ry) ** 2) ** 0.5
    return cx + dx * t, cy + dy * t


def diamond(cx, cy, dw, dh, label_lines):
    pts = f"{cx},{cy - dh/2} {cx + dw/2},{cy} {cx},{cy + dh/2} {cx - dw/2},{cy}"
    text_svg = ""
    if len(label_lines) == 1:
        text_svg = f'<text x="{cx}" y="{cy + 5}" text-anchor="middle" font-size="16" font-weight="700" fill="#111827">{label_lines[0]}</text>'
    else:
        text_svg = (
            f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" font-size="15" font-weight="700" fill="#111827">{label_lines[0]}</text>'
            f'<text x="{cx}" y="{cy + 15}" text-anchor="middle" font-size="15" font-weight="700" fill="#111827">{label_lines[1]}</text>'
        )
    return f'<polygon points="{pts}" fill="#e6d0fa" stroke="#3b2667" stroke-width="2"/>\n{text_svg}'


def build_svg():
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        # Title banner
        '<rect x="460" y="20" width="940" height="54" rx="14" fill="#0b386b"/>',
        '<text x="930" y="55" text-anchor="middle" font-size="27" font-weight="800" fill="#ffffff" letter-spacing="0.4">Wash Zambia – Entity Relationship Diagram</text>',
    ]

    # 1. Relationship lines (drawn underneath diamonds & entities)
    rel_lines = [
        # Users (1) -- Links_To -- (1) Customers
        [(402, 290), (850, 290)],
        # Customers (1) -- Places -- (M) Orders
        [(950, 322), (950, 622)],
        # Users (1) -- Creates -- (M) Orders (orthogonal above Orders ovals)
        [(372, 332), (372, 470), (890, 470), (890, 622)],
        # Users (1) -- Records -- (M) Payments
        [(310, 332), (310, 933)],
        # Customers (1) -- Makes -- (M) Payments (routed cleanly between Users/Orders)
        [(850, 308), (795, 308), (795, 425), (495, 425), (495, 865), (450, 865), (450, 933)],
        # Orders (1) -- Contains -- (M) Order_Items
        [(1048, 655), (1438, 655)],
        # Services (1) -- Defines Rate -- (M) Order_Items
        [(1540, 322), (1540, 623)],
        # Orders (1) -- Settled By -- (M) Payments
        [(910, 688), (910, 965), (485, 965)],
        # Orders (1) -- Has History -- (M) Order_Tracking_Logs
        [(990, 688), (990, 965), (1335, 965)],
    ]
    for pts in rel_lines:
        p_str = " ".join(f"{x},{y}" for x, y in pts)
        parts.append(f'<polyline points="{p_str}" fill="none" stroke="#1e293b" stroke-width="2.2" stroke-linejoin="round"/>')

    # 2. Attribute lines + ovals
    for ent_key, ax, ay, rx, ry, label, is_pk in ATTRIBUTES:
        ecx, ecy, ew, eh, _ = ENTITIES[ent_key]
        sx, sy = rect_edge_point(ecx, ecy, ew, eh, ax, ay)
        ex, ey = ellipse_edge_point(ax, ay, rx, ry, ecx, ecy)
        parts.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#1e293b" stroke-width="1.7"/>')

    for ent_key, ax, ay, rx, ry, label, is_pk in ATTRIBUTES:
        parts.append(
            f'<ellipse cx="{ax}" cy="{ay}" rx="{rx}" ry="{ry}" fill="#e9f4ff" stroke="#0f3a6e" stroke-width="1.8"/>'
        )
        deco = ' text-decoration="underline"' if is_pk else ''
        weight = '700' if is_pk else '600'
        parts.append(
            f'<text x="{ax}" y="{ay + 5}" text-anchor="middle" font-size="14.5" font-weight="{weight}" fill="#0f172a"{deco}>{label}</text>'
        )

    # 3. Relationship Diamonds
    diamonds = [
        (615, 290, 140, 78, ["Links_To"]),
        (950, 475, 130, 76, ["Places"]),
        (615, 470, 130, 76, ["Creates"]),
        (310, 680, 128, 76, ["Records"]),
        (495, 680, 124, 76, ["Makes"]),
        (1295, 655, 136, 78, ["Contains"]),
        (1540, 475, 148, 82, ["Defines", "Rate"]),
        (690, 965, 140, 78, ["Settled_By"]),
        (1175, 965, 148, 80, ["Has", "History"]),
    ]
    for dx, dy, dw, dh, lines in diamonds:
        parts.append(diamond(dx, dy, dw, dh, lines))

    # 4. Entity Boxes
    for key, (cx, cy, w, h, label) in ENTITIES.items():
        x = cx - w / 2
        y = cy - h / 2
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#bde0fe" stroke="#0b386b" stroke-width="2.5"/>'
        )
        parts.append(
            f'<text x="{cx}" y="{cy + 7}" text-anchor="middle" font-size="21" font-weight="800" fill="#0f172a">{label}</text>'
        )

    # 5. Cardinality Labels (1 and M)
    cardinalities = [
        # Links_To (1:1)
        (425, 276, "1"),
        (828, 276, "1"),
        # Places (1:M)
        (968, 348, "1"),
        (968, 608, "M"),
        # Creates (1:M)
        (388, 355, "1"),
        (872, 608, "M"),
        # Records (1:M)
        (292, 355, "1"),
        (327, 922, "M"),
        # Makes (1:M)
        (830, 326, "1"),
        (467, 922, "M"),
        # Contains (1:M)
        (1068, 642, "1"),
        (1418, 642, "M"),
        # Defines Rate (1:M)
        (1558, 348, "1"),
        (1558, 610, "M"),
        # Settled_By (1:M)
        (925, 716, "1"),
        (505, 952, "M"),
        # Has History (1:M)
        (975, 716, "1"),
        (1315, 952, "M"),
    ]
    for cx, cy, txt in cardinalities:
        parts.append(f'<text x="{cx}" y="{cy}" text-anchor="middle" font-size="18" font-weight="800" fill="#0f172a">{txt}</text>')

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
