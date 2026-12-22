"""Generate a classic black-and-white UML Use Case Diagram matching the uploaded Systrade style."""
import os
import subprocess

ARTIFACT_DIR = r"C:\Users\THANDO NCUBE\.gemini\antigravity\brain\b58a7784-052b-42d2-84a3-ff3b82a49e4e"
SVG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_ucd.svg")
HTML_PATH = os.path.join(ARTIFACT_DIR, "scratch", "ucd_render.html")
PNG_PATH = os.path.join(ARTIFACT_DIR, "wash_zambia_ucd.png")

WIDTH = 1050
HEIGHT = 1520

USE_CASES = [
    ("uc1", "Register Account (Email OTP)"),
    ("uc2", "Customer Login / Logout"),
    ("uc3", "Recover Password (Email Key)"),
    ("uc4", "Browse Services & Pricing"),
    ("uc5", "Book Laundry Pickup"),
    ("uc6", "Pay Online (MoMo / Card In Progress)"),
    ("uc7", "Track Laundry Order"),
    ("uc8", "View Invoice & Download Receipt"),
    ("uc9", "Manage Customers"),
    ("uc10", "Record Laundry Order"),
    ("uc11", "Update 6-Stage Order Status"),
    ("uc12", "Print Garment Tags"),
    ("uc13", "Record Counter Payment"),
    ("uc14", "Staff / Admin Login"),
    ("uc15", "Logout"),
    ("uc16", "Manage Services & Pricing"),
    ("uc17", "View Reports & Debtors Ledger"),
    ("uc18", "Export CSV Reports"),
    ("uc19", "Manage Settings & MoMo Lines"),
    ("uc20", "Create Staff / Admin Accounts"),
]

# Actor positions (cx, cy, label) and connected use-case indices (0-based)
ACTORS = [
    ("Customer", 115, 315, [0, 1, 2, 3, 4, 5, 6, 7]),
    ("Laundry Staff", 115, 760, [6, 7, 8, 9, 10, 11, 12, 13, 14]),
    ("Administrator", 115, 1235, [13, 14, 15, 16, 17, 18, 19]),
]


def draw_stick_actor(cx, cy, label):
    """Draw a classic UML stick-figure actor centered around (cx, cy)."""
    head_y = cy - 46
    neck_y = cy - 28
    arm_y = cy - 16
    hip_y = cy + 12
    foot_y = cy + 44
    return "\n".join([
        f'<circle cx="{cx}" cy="{head_y}" r="18" fill="#ffffff" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{cx}" y1="{neck_y}" x2="{cx}" y2="{hip_y}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{cx - 26}" y1="{arm_y}" x2="{cx + 26}" y2="{arm_y}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{cx}" y1="{hip_y}" x2="{cx - 22}" y2="{foot_y}" stroke="#000000" stroke-width="2.2"/>',
        f'<line x1="{cx}" y1="{hip_y}" x2="{cx + 22}" y2="{foot_y}" stroke="#000000" stroke-width="2.2"/>',
        f'<text x="{cx}" y="{foot_y + 24}" text-anchor="middle" font-size="18" font-weight="600" fill="#000000">{label}</text>',
    ])


def build_svg():
    box_x = 300
    box_y = 32
    box_w = 660
    box_h = 1456

    oval_cx = 640
    oval_rx = 225
    oval_ry = 26
    start_y = 128
    step_y = 68

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        # System Boundary Box
        f'<rect x="{box_x}" y="{box_y}" width="{box_w}" height="{box_h}" fill="#ffffff" stroke="#000000" stroke-width="2.4"/>',
        f'<text x="{box_x + box_w / 2}" y="{box_y + 42}" text-anchor="middle" font-size="27" font-weight="700" fill="#000000">Wash Zambia System</text>',
    ]

    # Association lines (fanning cleanly from right of actor's shoulder/arm area to left edge of each oval)
    for label, ax, ay, uc_indices in ACTORS:
        anchor_x = ax + 34
        anchor_y = ay - 12
        for idx in uc_indices:
            uc_cy = start_y + idx * step_y
            oval_left_x = oval_cx - oval_rx
            parts.append(
                f'<line x1="{anchor_x}" y1="{anchor_y}" x2="{oval_left_x}" y2="{uc_cy}" stroke="#000000" stroke-width="1.8"/>'
            )

    # Use Case Ovals
    for idx, (uid, text) in enumerate(USE_CASES):
        cy = start_y + idx * step_y
        safe_text = text.replace("&", "&amp;")
        parts.append(
            f'<ellipse cx="{oval_cx}" cy="{cy}" rx="{oval_rx}" ry="{oval_ry}" fill="#ffffff" stroke="#000000" stroke-width="2"/>'
        )
        parts.append(
            f'<text x="{oval_cx}" y="{cy + 6}" text-anchor="middle" font-size="16.5" font-weight="500" fill="#000000">{safe_text}</text>'
        )

    # Actors
    for label, ax, ay, _ in ACTORS:
        parts.append(draw_stick_actor(ax, ay, label))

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
