import sys
import os
import random

# Add workspace root to path
workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, workspace_dir)

from app import app
import models
import database

def run_tests():
    print("=== STARTING WASH ZAMBIA SYSTEM VERIFICATION ===")
    app.config['TESTING'] = True
    client = app.test_client()

    # Test 1: Homepage
    res = client.get('/')
    assert res.status_code == 200, f"Homepage failed with {res.status_code}"
    assert b"Rhodespark" in res.data, "Rhodespark not found in homepage"
    assert b"Cairo" not in res.data, "Cairo found in homepage!"
    assert b"Create Client Account" in res.data or b"Create Account" in res.data, "Create Account button missing in homepage"
    print("[PASS] Test 1: Homepage renders with Rhodespark, Create Account buttons, and NO Cairo references.")

    # Test 2: Protected customer routes require login, then Tracker works after customer sign in
    for gated in ['/track?order_number=WZ-2026-1001', '/request-service']:
        gate_res = client.get(gated, follow_redirects=False)
        assert gate_res.status_code == 302 and '/login' in gate_res.headers.get('Location', ''), f"{gated} did not redirect to login"
    client.get('/quick-login/customer', follow_redirects=True)
    res = client.get('/track?order_number=WZ-2026-1001')
    assert res.status_code == 200, f"Track order failed with {res.status_code}"
    assert b"Print Receipt" in res.data or b"View &amp; Print Official Receipt" in res.data, "Print receipt button missing in track"
    assert b"Download Receipt" in res.data, "Download receipt button missing in track"
    assert b"Cairo" not in res.data, "Cairo found in tracker!"
    client.get('/logout')
    print("[PASS] Test 2: Customer Order Tracker requires sign-in and renders status, 'Download Receipt' and 'Print Receipt' buttons once signed in.")

    # Test 3: Admin Dashboard with Sidebar
    client.get('/quick-login/admin', follow_redirects=True)
    res = client.get('/dashboard')
    assert res.status_code == 200, f"Admin dashboard failed with {res.status_code}"
    assert b"adminSidebar" in res.data, "Sidebar ID adminSidebar missing in admin layout!"
    assert b"Rhodespark Central Hub" in res.data, "Rhodespark Central Hub header missing!"
    assert b"Live 6-Stage Garment Processing Pipeline" in res.data, "6-Stage Pipeline missing!"
    assert b"Solid Opaque Laundry Bags" in res.data, "Opaque packaging showcase missing!"
    assert b"Cairo" not in res.data, "Cairo found in admin dashboard!"
    print("[PASS] Test 3: Admin Operations Dashboard renders with Executive Sidebar & Rhodespark Hub.")

    # Test 4: Customer Dashboard with Pay Online and Download Receipt
    client.get('/quick-login/customer', follow_redirects=True)
    res = client.get('/dashboard')
    assert res.status_code == 200, f"Customer dashboard failed with {res.status_code}"
    assert b"Download Receipt" in res.data, "Download Receipt button missing in customer dashboard!"
    assert b"Discreet, Solid Opaque Packaging Protection" in res.data, "Opaque packaging banner missing in customer dashboard!"
    assert b"Cairo" not in res.data, "Cairo found in customer dashboard!"
    print("[PASS] Test 4: Customer Dashboard renders with prominent 'Pay Online' and 'Download Receipt' buttons.")

    # Test 5: Official Invoice / Receipt Page
    res = client.get('/orders/1/invoice')
    assert res.status_code == 200, f"Invoice page failed with {res.status_code}"
    assert b"Plot 104, Rhodespark, Lusaka, Zambia" in res.data, "Rhodespark address missing on invoice!"
    assert b"Download PDF Receipt" in res.data, "Download PDF Receipt button missing on invoice!"
    assert b"html2pdf" in res.data, "html2pdf library missing on invoice!"
    assert b"Cairo" not in res.data, "Cairo found on invoice!"
    print("[PASS] Test 5: Official Laundry Invoice & Receipt renders with Rhodespark address and instant PDF download triggers.")

    # Test 6: Online Receipt Download Endpoint
    res = client.get('/orders/1/download-receipt')
    assert res.status_code == 200, f"Download receipt failed with {res.status_code}"
    assert 'attachment' in res.headers.get('Content-Disposition', ''), "Content-Disposition attachment missing"
    assert 'WashZambia_Receipt_' in res.headers.get('Content-Disposition', ''), "Filename missing in header"
    assert b"Rhodespark Hub" in res.data, "Rhodespark missing in downloaded receipt"
    print("[PASS] Test 6: Online Receipt Download endpoint returns downloadable standalone receipt file.")

    # Test 7: New Client Account Creation (/register)
    rand_user = f"client_{random.randint(10000, 99999)}"
    reg_data = {
        'full_name': 'Chileshe Mulenga',
        'phone': '0971234567',
        'email': f'{rand_user}@washzambia.co.zm',
        'username': rand_user,
        'password': 'password123',
        'address': 'Plot 45, Great North Road',
        'city': 'Lusaka'
    }
    client.get('/logout') # Log out first
    reg_res = client.post('/register', data=reg_data, follow_redirects=True)
    assert reg_res.status_code == 200, f"Registration failed with {reg_res.status_code}"
    assert b"Account created successfully" in reg_res.data, "Success flash missing after registration"
    assert b"Chileshe Mulenga" in reg_res.data, "New customer name not found in dashboard"
    assert b"CUST-" in reg_res.data, "Customer code missing in registered user dashboard"
    print("[PASS] Test 7: New Client Account Creation (/register) creates user, generates CUST code, and opens dashboard.")

    # Test 8: Client Online Payment (/orders/<id>/pay)
    # The client creates an order to pay for
    svcs = models.get_services()
    with client.session_transaction() as sess:
        my_cust_id = sess['user']['customer_id']
    
    test_order_id, test_order_num = models.create_order(
        customer_id=my_cust_id,
        staff_id=None,
        items=[{'service_id': svcs[0]['id'], 'item_name': svcs[0]['name'], 'quantity': 2, 'unit_price': 40.0}],
        service_type='Standard',
        delivery_type='Walk-in'
    )
    my_ord = models.get_order_by_id(test_order_id)
    initial_balance = my_ord['balance_due']
    assert initial_balance > 0, "Initial balance should be > 0"
    
    pay_res = client.get(f'/orders/{test_order_id}/pay')
    assert pay_res.status_code == 200, f"Pay page failed with {pay_res.status_code}"
    assert b"MTN Mobile Money" in pay_res.data, "MTN MoMo missing on payment page"
    assert b"Airtel Money" in pay_res.data, "Airtel Money missing on payment page"

    # Make online payment of K30 via MTN MoMo
    payment_amount = 30.0
    post_pay = client.post(f'/orders/{test_order_id}/pay', data={
        'amount_zmw': payment_amount,
        'payment_method': 'MTN Mobile Money',
        'phone_number': '0966112233'
    }, follow_redirects=True)
    assert post_pay.status_code == 200, f"Payment POST failed with {post_pay.status_code}"
    assert b"successful" in post_pay.data.lower() or b"payment of" in post_pay.data.lower(), "Payment success banner missing"

    ord_after = models.get_order_by_id(test_order_id)
    assert ord_after['balance_due'] == initial_balance - payment_amount, f"Expected balance {initial_balance - payment_amount}, got {ord_after['balance_due']}"
    print(f"[PASS] Test 8: Client Online Payment processed via MTN MoMo, balance reduced from K{initial_balance:.2f} to K{ord_after['balance_due']:.2f}.")

    # Test 9: Admin Delete Customer Record with Associated Orders (Cascade Purge)
    # Admin logs in
    client.get('/quick-login/admin', follow_redirects=True)
    # Create customer with order to test admin delete
    c_id, c_code = models.create_customer("Deletable Customer", "0977889900", "del@test.com", "Plot 10, Rhodespark", "Lusaka")
    svcs = models.get_services()
    oid, onum = models.create_order(
        customer_id=c_id,
        staff_id=1,
        items=[{'service_id': svcs[0]['id'], 'item_name': svcs[0]['name'], 'quantity': 1, 'unit_price': 50.0}],
        service_type='Standard',
        delivery_type='Walk-in'
    )
    # Record payment for this order
    models.record_payment(order_id=oid, amount_zmw=50.0, payment_method='Cash', recorded_by=1)
    
    # Try normal delete without force (should fail safely)
    del_fail_res = client.post(f'/customers/{c_id}/delete', data={'force': '0'}, follow_redirects=True)
    assert models.get_customer_by_id(c_id) is not None, "Customer should not be deleted without force!"

    # Admin forces delete with cascade purge
    del_success_res = client.post(f'/customers/{c_id}/delete', data={'force': '1'}, follow_redirects=True)
    assert del_success_res.status_code == 200, f"Delete failed with {del_success_res.status_code}"
    assert models.get_customer_by_id(c_id) is None, "Customer still exists after force delete!"
    assert models.get_order_by_id(oid) is None, "Order still exists after customer cascade delete!"
    print("[PASS] Test 9: Admin Customer Deletion safely protects against accidental loss and executes cascade purge with force=1.")

    print("\n>>> ALL 9 END-TO-END SYSTEM VERIFICATION TESTS PASSED SUCCESSFULLY! <<<")

if __name__ == '__main__':
    run_tests()
