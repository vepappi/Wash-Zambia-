with open('scratch/washzambia_page.html', 'r', encoding='utf-8') as f:
    text = f.read()

import urllib.request, ssl, re
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
req = urllib.request.Request('https://www.washzambia.com/assets/index-D4JdKt2x.js', headers={'User-Agent': 'Mozilla/5.0'})
resp = urllib.request.urlopen(req, context=ctx)
js_text = resp.read().decode('utf-8', errors='ignore')

# Extract interesting strings from the JS bundle
strings = re.findall(r'"([^"\\]{15,120})"', js_text)
print("Found strings count:", len(strings))
with open('scratch/washzambia_strings.txt', 'w', encoding='utf-8') as f:
    for s in strings:
        if any(w in s.lower() for w in ['wash', 'laundry', 'clean', 'delivery', 'rhodes', 'thornpark', 'branch', 'pickup', 'price', 'quality', 'garment', 'hours']):
            f.write(s + '\n')
print("Extracted strings written to scratch/washzambia_strings.txt")
