"""
test_request.py — Script diagnosa untuk cek koneksi ke API FASIH
Jalankan: python test_request.py
"""
import json

# ─── KONFIGURASI ──────────────────────────────────────────────────────────────
COOKIE = """PASTE SELURUH COOKIE DI SINI"""

XSRF_TOKEN = "PASTE XSRF TOKEN DI SINI"


ENDPOINT = "https://fasih-sm.bps.go.id/api/analytic/api/v2/assignment/datatable-all-user-survey-periode"

# Payload — sudah ditambah surveyId & surveyPeriodId dari URL browser
PAYLOAD = {
    "start": 0,
    "length": 5,
    "columns": [
        {"data": "id", "orderable": True},
        {"data": "codeIdentity", "orderable": True},
        {"data": "data1", "orderable": True},
    ],
    "order": [],
    "search": {"value": ""},
    "region": "false",
    "surveyId": "2e31188c-a617-4163-8056-edccf93d8d79",
    "surveyPeriodId": "d63e9832-13c6-4ec7-bf5b-59229c2f90f9",
    "assignmentErrorStatusType": -1,
    "filterTargetType": "TARGET_ONLY"
}
# ──────────────────────────────────────────────────────────────────────────────

headers = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Accept-Encoding": "gzip, deflate, br",
    "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
    "Origin": "https://fasih-sm.bps.go.id",
    "Referer": "https://fasih-sm.bps.go.id/",
    "X-XSRF-TOKEN": XSRF_TOKEN,
    "Cookie": COOKIE,
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}

print("=" * 60)
print("TEST KONEKSI API FASIH — Session Baru")
print("=" * 60)

try:
    from curl_cffi import requests as curl_requests
    from curl_cffi.const import CurlHttpVersion

    combos = [
        ("chrome120", CurlHttpVersion.V1_1),
        ("chrome110", CurlHttpVersion.V1_1),
        ("chrome136", CurlHttpVersion.V1_1),
        ("chrome120", CurlHttpVersion.V2_0),
        ("safari17_0", CurlHttpVersion.V1_1),
    ]
    success = False
    for i, (profile, http_ver) in enumerate(combos, start=1):
        ver_label = "HTTP/1.1" if http_ver == CurlHttpVersion.V1_1 else "HTTP/2"
        print(f"\n[{i}] curl_cffi '{profile}' + {ver_label} ...")
        try:
            r = curl_requests.post(
                ENDPOINT,
                json=PAYLOAD,
                headers=headers,
                impersonate=profile,
                http_version=http_ver,
                timeout=20,
            )
            print(f"    Status: {r.status_code}")
            if r.status_code == 200:
                data = r.json()
                print(f"    ✅ BERHASIL! '{profile}' + {ver_label}")
                print(f"    totalHit={data.get('totalHit')}, searchData={len(data.get('searchData', []))} baris")
                if data.get("searchData"):
                    print(f"    Contoh field baris pertama: {list(data['searchData'][0].keys())[:10]}")
                print(f"\n>>> CATAT: profil='{profile}', http={ver_label} <<<")
                success = True
                break
            else:
                print(f"    ❌ HTTP {r.status_code}: {r.text[:250]}")
        except Exception as e:
            print(f"    ❌ Error: {e}")

    if not success:
        print("\n⚠ Semua kombinasi gagal.")
        print("  → Solusi: gunakan Playwright (browser nyata). Jalankan:")
        print("    pip install playwright")
        print("    python -m playwright install chromium")

except ImportError:
    print("❌ curl_cffi belum terinstall: pip install curl_cffi")

# Fallback biasa
print("\n[6] Fallback requests biasa ...")
try:
    import requests, urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    r = requests.post(ENDPOINT, json=PAYLOAD, headers=headers, timeout=15, verify=False)
    print(f"    Status: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        print(f"    ✅ BERHASIL! totalHit={data.get('totalHit')}")
    else:
        print(f"    ❌ {r.status_code}: {r.text[:300]}")
except Exception as e:
    print(f"    ❌ Error: {e}")

print("\n" + "=" * 60)
print("Selesai.")
print("=" * 60)
