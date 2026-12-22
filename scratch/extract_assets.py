import urllib.request
import re
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

for js_file in ['/assets/index-D4JdKt2x.js', '/assets/index-Bu88MwAc.css']:
    url = f"https://www.washzambia.com{js_file}"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            content = resp.read().decode('utf-8', errors='ignore')
            print(f"Fetched {js_file}, size: {len(content)}")
            # search for image urls (.png, .jpg, .jpeg, .webp, .svg, or assets/)
            matches = set(re.findall(r'https?://[^\s"\'\<\>]+?\.(?:png|jpg|jpeg|webp|svg)', content, re.IGNORECASE))
            local_matches = set(re.findall(r'["\'](/assets/[^\s"\'\<\>]+?\.(?:png|jpg|jpeg|webp|svg))["\']', content, re.IGNORECASE))
            print(f"Found {len(matches)} external image URLs in {js_file}")
            for m in matches:
                print("  URL:", m)
            print(f"Found {len(local_matches)} local image assets in {js_file}")
            for m in local_matches:
                print("  LOCAL:", m)
    except Exception as e:
        print(f"Error fetching {url}: {e}")
