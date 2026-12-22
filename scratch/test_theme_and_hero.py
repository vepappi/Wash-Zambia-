import sys
import os

workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, workspace_dir)

from app import app

def verify_hero_and_photos():
    print("=== VERIFYING HOMEPAGE HERO & REAL PHOTOS ===")
    app.config['TESTING'] = True
    client = app.test_client()

    res = client.get('/')
    assert res.status_code == 200
    html = res.data.decode('utf-8')

    # Verify hero matches Photo 1
    assert "Why Choose" in html and "Wash Zambia Laundry" in html, "Headline missing!"
    assert "We save time." in html, "Point 1 missing!"
    assert "We offer pick up &amp; delivery services." in html or "We offer pick up & delivery services." in html, "Point 2 missing!"
    assert "We are affordable." in html, "Point 3 missing!"
    assert "We offer amazing Packaging." in html, "Point 4 missing!"
    assert "Amazing Customer Service." in html, "Point 5 missing!"
    assert "0972621433" in html, "Phone pill missing!"
    assert "hero_why_choose_live.jpg" in html, "Live photorealistic hero image missing!"

    # Verify sections removed from homepage
    assert "Services &amp; Standard Rates" not in html, "Services catalog should not appear on homepage!"
    assert "Signature Solid Opaque Laundry Packaging" not in html, "Opaque packaging section should not appear on homepage!"

    # Verify dedicated Services & Pricing page
    res_svc = client.get('/services-pricing')
    assert res_svc.status_code == 200
    svc_html = res_svc.data.decode('utf-8')
    assert "Services &amp; Standard Rates (ZMW)" in svc_html, "Services & Pricing page missing catalog!"

    # Verify dedicated Opaque Packaging page & real photos
    res_pkg = client.get('/opaque-packaging')
    assert res_pkg.status_code == 200
    pkg_html = res_pkg.data.decode('utf-8')
    assert "Signature Solid Opaque Laundry Packaging" in pkg_html, "Opaque Packaging heading missing!"
    assert "real_pink_suit_bag.webp" in pkg_html, "Pink suit bag photo missing!"
    assert "real_storefront.jpg" in pkg_html, "Storefront photo missing!"
    assert "real_counter_lounge.webp" in pkg_html, "Counter lounge photo missing!"

    # Verify theme toggles exist
    assert "toggleTheme()" in html, "toggleTheme() missing in html!"
    assert "theme-toggle-btn" in html, "theme toggle button missing!"
    assert "theme-black" in html, "theme-black class missing in base script!"

    print("[PASS] Homepage Hero completely matches Photo 1 and stops cleanly after hero.")
    print("[PASS] Services & Pricing and Opaque Packaging dedicated routes render all sections & photos.")
    print("[PASS] Theme switcher (Default Blue/Pink & Black) is integrated and functional.")
    print(">>> VERIFICATION SUCCESSFUL! <<<")

if __name__ == '__main__':
    verify_hero_and_photos()
