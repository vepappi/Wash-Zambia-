import sys
import os

workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, workspace_dir)

from app import app

def test_blue_pink_theme():
    print("=== TESTING STRICT BLUE & PINK THEME INTEGRATION ===")
    app.config['TESTING'] = True
    client = app.test_client()

    routes = [
        ('/', 'Homepage'),
        ('/services-pricing', 'Services & Pricing Page'),
        ('/opaque-packaging', 'Opaque Packaging Page'),
        ('/login', 'Customer Login Page'),
        ('/admin/login', 'Admin / Staff Login Page'),
        ('/register', 'Register Page'),
    ]

    for url, name in routes:
        res = client.get(url)
        assert res.status_code == 200, f"{name} ({url}) returned {res.status_code}"
        data = res.data.decode('utf-8')
        for forbidden in ['zamgreen', 'zamorange', 'text-emerald-', 'bg-emerald-', 'text-amber-', 'bg-amber-']:
            assert forbidden not in data, f"Found forbidden '{forbidden}' in {name}!"
        print(f"[PASS] {name} is clean of non-blue/pink colors.")

    for protected_url in ['/track?order_number=WZ-2026-1001', '/request-service']:
        res = client.get(protected_url, follow_redirects=False)
        assert res.status_code == 302 and '/login' in res.headers.get('Location', ''), f"{protected_url} should redirect to login"

    # Test Admin Dashboard & Admin views
    client.get('/quick-login/admin', follow_redirects=True)
    admin_routes = [
        ('/dashboard', 'Admin Dashboard'),
        ('/orders', 'Orders List'),
        ('/orders/1', 'Order Detail View'),
        ('/orders/1/invoice', 'Official Invoice / Receipt'),
        ('/customers', 'Customer Directory'),
        ('/customers/1', 'Customer Detail View'),
        ('/payments', 'Payments Ledger'),
        ('/reports', 'Reports & Analytics'),
        ('/services', 'Services Management'),
        ('/settings', 'System Configuration'),
    ]

    for url, name in admin_routes:
        res = client.get(url)
        assert res.status_code == 200, f"{name} ({url}) returned {res.status_code}"
        data = res.data.decode('utf-8')
        for forbidden in ['zamgreen', 'zamorange', 'text-emerald-', 'bg-emerald-', 'text-amber-', 'bg-amber-']:
            assert forbidden not in data, f"Found forbidden '{forbidden}' in {name}!"
        print(f"[PASS] {name} is clean of non-blue/pink colors.")

    # Test Customer Dashboard & Customer Protected Routes
    client.get('/quick-login/customer', follow_redirects=True)
    for url, name in [
        ('/dashboard', 'Customer Dashboard'),
        ('/track?order_number=WZ-2026-1001', 'Order Tracker'),
        ('/request-service', 'Request Service Page'),
    ]:
        res = client.get(url)
        assert res.status_code == 200, f"{name} returned {res.status_code}"
        data = res.data.decode('utf-8')
        for forbidden in ['zamgreen', 'zamorange', 'text-emerald-', 'bg-emerald-', 'text-amber-', 'bg-amber-']:
            assert forbidden not in data, f"Found forbidden '{forbidden}' in {name}!"
        print(f"[PASS] {name} is clean of non-blue/pink colors.")

    print("\n>>> ALL BLUE & PINK THEME TESTS PASSED PERFECTLY! <<<")

if __name__ == '__main__':
    test_blue_pink_theme()
