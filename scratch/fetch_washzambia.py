import urllib.request
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

req = urllib.request.Request('https://www.washzambia.com', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
try:
    with urllib.request.urlopen(req, timeout=10, context=ctx) as response:
        html = response.read().decode('utf-8', errors='ignore')
        with open('scratch/washzambia_page.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print("Written to scratch/washzambia_page.html")
except Exception as e:
    print("FETCH ERROR:", e)
