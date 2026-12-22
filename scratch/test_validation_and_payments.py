"""Automated verification for Wash Zambia input validation & online payment rules."""
import os
import sys
import tempfile

workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, workspace_dir)

import database

# Use an isolated temporary SQLite database so real data is untouched
_tmp_db_fd, _tmp_db_path = tempfile.mkstemp(prefix="wz_val_test_", suffix=".db")
os.close(_tmp_db_fd)
database.DB_PATH = _tmp_db_path

import seed_data
seed_data.seed_all()

from app import app
import models


def run_all():
    app.config['TESTING'] = True
    client = app.test_client()

    # Create a test customer & order for online payment and tracking tests
    cust_uid, err = models.create_user(
        "testcust", "secret123", "Mutale Banda", "mutale@example.com", "0971112233", role="customer"
    )
    assert err is None, f"Failed creating test customer user: {err}"
    cust_id, _ = models.create_customer(
        "Mutale Banda", "0971112233", "mutale@example.com", "Plot 10, Kabulonga", "Lusaka", user_id=cust_uid
    )
    svcs = models.get_services(active_only=True)
    order_id, order_num = models.create_order(
        customer_id=cust_id,
        staff_id=1,
        items=[{"service_id": svcs[0]["id"], "item_name": svcs[0]["name"], "quantity": 2, "unit_price": 50.0}],
        service_type="Standard",
        delivery_type="Walk-in",
    )

    # 1. Login as customer and inspect /orders/<id>/pay UI and unpaid receipt blocking
    res = client.post("/login", data={"username": "testcust", "password": "secret123"}, follow_redirects=True)
    assert res.status_code == 200

    # Verify consulting MTN number 0764304163 is shown and old 07764304163 is gone
    home_html = client.get("/").data.decode("utf-8")
    assert "0764304163" in home_html, "Consulting MTN number 0764304163 missing on homepage!"
    assert "07764304163" not in home_html, "Old MTN number 07764304163 still present on homepage!"
    svc_html = client.get("/services-pricing").data.decode("utf-8")
    assert "0764304163" in svc_html and "07764304163" not in svc_html, "Consulting MTN number wrong on services-pricing!"

    # Verify unpaid order CANNOT download or generate a receipt before any payment is entered
    dl_unpaid = client.get(f"/orders/{order_id}/download-receipt", follow_redirects=False)
    assert dl_unpaid.status_code == 302, "Unpaid order should redirect instead of generating a receipt file!"
    inv_unpaid = client.get(f"/orders/{order_id}/invoice").data.decode("utf-8")
    assert "Receipt available after payment" in inv_unpaid
    assert "Download PDF Receipt" not in inv_unpaid, "Unpaid order should not show Download PDF Receipt!"
    print("[PASS] 0. Consulting MTN number is 0764304163 and unpaid orders cannot generate/download receipts.")

    pay_page = client.get(f"/orders/{order_id}/pay")
    assert pay_page.status_code == 200
    html = pay_page.data.decode("utf-8")
    assert "In Progress" in html, "Card 'In Progress' text missing on pay.html"
    assert "Airtel numbers only (097 or 077)" in html or "Airtel" in html
    print("[PASS] 1. Online payment UI renders Card as 'In Progress' and loads without template errors.")

    # 2. Card online payment must be rejected ("In Progress")
    for card_method in ["Card", "Debit/Credit Card", "Bank Transfer / Card"]:
        r = client.post(
            f"/orders/{order_id}/pay",
            data={"amount_zmw": "50.00", "payment_method": card_method, "card_number": "4242424242424242"},
            follow_redirects=True,
        )
        assert r.status_code == 200
        assert b"In Progress" in r.data, f"Card method '{card_method}' was not rejected with In Progress!"
    assert models.get_order_by_id(order_id)["paid_amount"] == 0.0, "Card payment should not record any payment!"
    print("[PASS] 2. Online Card payment submissions are rejected with 'In Progress'.")

    # 3. Carrier enforcement on Airtel Money, MTN Mobile Money, Zamtel Kwacha
    carrier_cases = [
        # (method, bad_numbers, good_number, expected_amt)
        ("Airtel Money", ["0961234567", "0761234567", "0951234567", "0751234567", "09712", "abc", ""], "0971234567", 10.0),
        ("MTN Mobile Money", ["0971234567", "0771234567", "0951234567", "0751234567", "09612", "xyz", ""], "0761234567", 10.0),
        ("Zamtel Kwacha", ["0971234567", "0771234567", "0961234567", "0761234567", "09512", "hello", ""], "+260951234567", 10.0),
    ]
    expected_paid = 0.0
    for method, bad_nums, good_num, amt in carrier_cases:
        for bad in bad_nums:
            r = client.post(
                f"/orders/{order_id}/pay",
                data={"amount_zmw": str(amt), "payment_method": method, "phone_number": bad},
                follow_redirects=True,
            )
            assert models.get_order_by_id(order_id)["paid_amount"] == expected_paid, (
                f"{method} accepted invalid/wrong-carrier number '{bad}'!"
            )
        r_ok = client.post(
            f"/orders/{order_id}/pay",
            data={"amount_zmw": str(amt), "payment_method": method, "phone_number": good_num},
            follow_redirects=True,
        )
        assert r_ok.status_code == 200
        expected_paid += amt
        assert abs(models.get_order_by_id(order_id)["paid_amount"] - expected_paid) < 0.01, (
            f"{method} rejected valid number '{good_num}'!"
        )
    print("[PASS] 3. Airtel Money, MTN MoMo, and Zamtel Kwacha strictly enforce their own carrier prefixes only.")

    # After a real payment is recorded, receipt download & invoice receipt mode MUST work
    dl_paid = client.get(f"/orders/{order_id}/download-receipt")
    assert dl_paid.status_code == 200 and b"Wash Zambia Official Receipt" in dl_paid.data
    inv_paid = client.get(f"/orders/{order_id}/invoice").data.decode("utf-8")
    assert "Download PDF Receipt" in inv_paid
    print("[PASS] 3b. Once payment > 0 is recorded, receipt generation & download work normally.")

    # 4. Payment amount validation (reject <= 0, non-numeric, overpayment)
    for bad_amt in ["0", "-20", "abc", "nan", "500.00"]:
        client.post(
            f"/orders/{order_id}/pay",
            data={"amount_zmw": bad_amt, "payment_method": "Airtel Money", "phone_number": "0771234567"},
            follow_redirects=True,
        )
        assert abs(models.get_order_by_id(order_id)["paid_amount"] - expected_paid) < 0.01, (
            f"Accepted invalid payment amount '{bad_amt}'!"
        )
    print("[PASS] 4. Invalid, negative, zero, and overpayment amounts are rejected.")

    # 5. Customer /request-service validation
    r_bad_req = client.post(
        "/request-service",
        data={
            "full_name": "12345",
            "phone": "0999999999",
            "address": "Plot 14, Kabulonga",
            "service_ids[]": [str(svcs[0]["id"])],
        },
        follow_redirects=True,
    )
    assert r_bad_req.status_code == 200
    assert len(models.get_orders(customer_id=cust_id)) == 1, "Invalid service request should be rejected!"
    print("[PASS] 5. /request-service rejects invalid name and non-Zambian phone number.")

    # 6. /register strict input validation
    client.get("/logout")
    bad_registrations = [
        {"full_name": "John123", "phone": "0971234567", "email": "j@example.com", "username": "john1", "password": "password1"},
        {"full_name": "John Banda", "phone": "12345", "email": "j@example.com", "username": "john2", "password": "password1"},
        {"full_name": "John Banda", "phone": "0971234567", "email": "not-an-email", "username": "john3", "password": "password1"},
        {"full_name": "John Banda", "phone": "0971234567", "email": "j@example.com", "username": "ab", "password": "password1"},
        {"full_name": "John Banda", "phone": "0971234567", "email": "j@example.com", "username": "john4", "password": "      "},
    ]
    for payload in bad_registrations:
        r = client.post("/register", data=payload, follow_redirects=False)
        assert r.status_code == 200, f"Invalid registration payload unexpectedly redirected: {payload}"
    print("[PASS] 6. /register rejects invalid names, phones, emails, usernames, and blank passwords.")

    # 7. Admin routes validation (customers, orders, services, settings)
    res_adm = client.post("/admin/login", data={"username": "admin2", "password": "admin123"}, follow_redirects=True)
    assert res_adm.status_code == 200

    # Customer create invalid phone / name
    before_cust_cnt = len(models.get_customers())
    client.post("/customers/new", data={"full_name": "Bad@Name!", "phone": "0971234567"}, follow_redirects=True)
    client.post("/customers/new", data={"full_name": "Good Name", "phone": "0881234567"}, follow_redirects=True)
    assert len(models.get_customers()) == before_cust_cnt, "Invalid customer records were created!"
    print("[PASS] 7. /customers/new rejects invalid names and invalid phone prefixes.")

    # Order create: reject negative fee, fractional piece qty, discount > total, past due date
    before_ord_cnt = len(models.get_orders())
    client.post("/orders/new", data={
        "customer_id": str(cust_id),
        "service_id[]": [str(svcs[1]["id"])],  # piece-based service
        "item_name[]": ["Shirt"],
        "quantity[]": ["1.5"],  # fractional piece -> reject!
        "unit_price[]": ["20"],
    }, follow_redirects=True)
    client.post("/orders/new", data={
        "customer_id": str(cust_id),
        "service_id[]": [str(svcs[0]["id"])],
        "item_name[]": ["Laundry"],
        "quantity[]": ["2"],
        "unit_price[]": ["25"],
        "discount": "999",  # discount > gross total -> reject!
    }, follow_redirects=True)
    assert len(models.get_orders()) == before_ord_cnt, "Invalid orders were created!"
    print("[PASS] 8. /orders/new rejects fractional piece quantities and excessive discounts.")

    # Settings: reject Airtel number in momo_mtn, MTN number in momo_airtel
    orig_mtn = models.get_settings().get("momo_mtn")
    client.post("/settings", data={
        "form_action": "update_settings",
        "business_name": "Wash Zambia",
        "momo_mtn": "0971234567",  # Airtel number in MTN slot -> reject!
        "momo_airtel": "0972621433",
        "momo_zamtel": "0955738894",
    }, follow_redirects=True)
    assert models.get_settings().get("momo_mtn") == orig_mtn, "Airtel number was saved into MTN merchant slot!"

    client.post("/settings", data={
        "form_action": "update_settings",
        "business_name": "Wash Zambia",
        "momo_mtn": "0764304163",  # Valid MTN
        "momo_airtel": "0972621433",  # Valid Airtel
        "momo_zamtel": "0955738894",  # Valid Zamtel
    }, follow_redirects=True)
    assert models.get_settings().get("momo_mtn") == "0764304163", "Valid MTN merchant number failed to save!"
    print("[PASS] 9. /settings strictly enforces carrier numbers per Mobile Money merchant slot.")

    # Render all main pages to confirm zero template errors & Rhodespark branch location
    location_pages = {
        "/", "/opaque-packaging", "/dashboard", "/settings",
        f"/orders/{order_id}/invoice", f"/orders/{order_id}/tags", f"/orders/{order_id}/download-receipt"
    }
    for url in ["/", "/services-pricing", "/opaque-packaging", "/dashboard", "/orders", "/orders/new",
                f"/orders/{order_id}", f"/orders/{order_id}/invoice", f"/orders/{order_id}/tags",
                f"/orders/{order_id}/download-receipt", "/customers", "/customers/new", "/payments",
                "/services", "/reports", "/settings", "/track", "/static/js/main.js"]:
        r = client.get(url)
        assert r.status_code == 200, f"Route {url} returned HTTP {r.status_code}"
        body = r.data.decode("utf-8", errors="ignore")
        assert "thornpark" not in body.lower() and "thorn park" not in body.lower(), f"Found Thornpark on {url}!"
        if url in location_pages:
            assert "Rhodespark" in body, f"Missing Rhodespark on {url}!"

    client.get("/logout")
    for url in ["/login", "/admin/login", "/register", "/forgot-password"]:
        r = client.get(url)
        assert r.status_code == 200, f"Public auth route {url} returned HTTP {r.status_code}"
        body = r.data.decode("utf-8", errors="ignore")
        assert "thornpark" not in body.lower() and "thorn park" not in body.lower(), f"Found Thornpark on {url}!"
        if url in {"/login", "/register"}:
            assert "Rhodespark" in body, f"Missing Rhodespark on {url}!"
    print("[PASS] 10. All routes render HTTP 200 cleanly with Rhodespark location and zero Thornpark references.")
    print("\n>>> ALL VALIDATION & ONLINE PAYMENT TESTS PASSED! <<<")


if __name__ == "__main__":
    try:
        run_all()
    finally:
        try:
            os.remove(_tmp_db_path)
        except OSError:
            pass
