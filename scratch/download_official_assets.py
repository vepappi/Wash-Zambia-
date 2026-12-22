import urllib.request
import ssl
import os

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

assets = [
    ('logo.webp', 'https://www.washzambia.com/assets/wash-zambia-logo-C3gALc6H.webp'),
    ('logo_cropped.webp', 'https://www.washzambia.com/assets/wash-zambia-logo-cropped-A0t_re9C.webp'),
    ('hero.webp', 'https://www.washzambia.com/assets/wash-zambia-hero-generated-JxqrzuH9.webp'),
    ('dry_cleaning.webp', 'https://www.washzambia.com/assets/dry-cleaning-BrOAvIWV.webp'),
    ('wash_fold.webp', 'https://www.washzambia.com/assets/wash-fold-DEdZkEzm.webp'),
    ('ironing_service.webp', 'https://www.washzambia.com/assets/ironing-service-CIT8Fjqs.webp'),
    ('industrial_laundry.webp', 'https://www.washzambia.com/assets/industrial-laundry-BbsqhLDh.webp'),
    ('shoes_accessories.webp', 'https://www.washzambia.com/assets/shoes-accessories-generated-azPpS_gP.webp'),
    ('outlet_rhodes_park.webp', 'https://www.washzambia.com/assets/outlet-rhodes-park-CeFkt_KH.webp'),
    ('outlet_lilayi.webp', 'https://www.washzambia.com/assets/outlet-lilayi-fy6O930W.webp'),
    ('hero_prices.webp', 'https://www.washzambia.com/assets/hero-prices-R5GdXWYu.webp'),
    ('about_promo.webp', 'https://www.washzambia.com/assets/about-promo-BfzaaBaR.webp'),
    ('process_bg.webp', 'https://www.washzambia.com/assets/process-bg-xG44LH52.webp'),
    ('official_logo.png', 'https://storage.googleapis.com/gpt-engineer-file-uploads/hfFsltNdouUsieK0lmbWO9FSxz83/social-images/social-1768828737761-LOGO.png'),
]

out_dir = 'static/images'
os.makedirs(out_dir, exist_ok=True)

for fname, url in assets:
    target_path = os.path.join(out_dir, fname)
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            data = resp.read()
            with open(target_path, 'wb') as f:
                f.write(data)
            print(f"Downloaded {fname} ({len(data)} bytes) from {url}")
    except Exception as e:
        print(f"Failed {fname} ({url}): {e}")
