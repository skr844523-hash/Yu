import os, sqlite3, secrets, hashlib
from datetime import datetime, timezone
from flask import Flask, request, jsonify, render_template_string, abort

APP_SECRET = os.environ.get("SASA_ADMIN_PASSWORD", "change-this-password")
DB = os.environ.get("SASA_DB", "sasa_gateway.db")
app = Flask(__name__)

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS merchants(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, api_key_hash TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS payments(
            id TEXT PRIMARY KEY, merchant_id TEXT NOT NULL, amount INTEGER NOT NULL,
            currency TEXT NOT NULL, phone TEXT NOT NULL, status TEXT NOT NULL,
            reference TEXT NOT NULL, created_at TEXT NOT NULL, paid_at TEXT)""")
        row = con.execute("SELECT id FROM merchants LIMIT 1").fetchone()
        if not row:
            mid = "SASA-MERCHANT-001"
            raw = "sk_test_" + secrets.token_urlsafe(24)
            con.execute("INSERT INTO merchants VALUES(?,?,?,?)",
                        (mid, "My First App", hashlib.sha256(raw.encode()).hexdigest(),
                         datetime.now(timezone.utc).isoformat()))
            with open("merchant_credentials.txt", "w") as f:
                f.write(f"Merchant ID: {mid}\nAPI Key (save privately): {raw}\n")
init_db()

def auth_merchant():
    mid = request.headers.get("X-Merchant-ID", "")
    key = request.headers.get("X-API-Key", "")
    if not mid or not key:
        abort(401, "Missing merchant credentials")
    with db() as con:
        row = con.execute("SELECT api_key_hash FROM merchants WHERE id=?", (mid,)).fetchone()
    if not row or not secrets.compare_digest(row["api_key_hash"], hashlib.sha256(key.encode()).hexdigest()):
        abort(401, "Invalid merchant credentials")
    return mid

@app.get("/")
def home():
    with db() as con:
        merchants = con.execute("SELECT id,name,created_at FROM merchants ORDER BY created_at").fetchall()
        payments = con.execute("SELECT * FROM payments ORDER BY created_at DESC LIMIT 30").fetchall()
    html = """
    <!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>SASA GATEWAY</title>
    <style>
    body{margin:0;background:#0c0d10;color:#f4f4f5;font-family:Arial;padding:20px}
    .wrap{max-width:900px;margin:auto}.card{background:#17191f;border:1px solid #30323a;border-radius:18px;padding:18px;margin:14px 0}
    h1{color:#d8b45d}.muted{color:#a1a1aa;font-size:13px}table{width:100%;border-collapse:collapse}
    td,th{padding:10px;border-bottom:1px solid #30323a;text-align:right;font-size:13px}
    .ok{color:#6ee7a0}.pending{color:#facc75}code{word-break:break-all;color:#e7cb82}
    </style><div class="wrap"><h1>SASA GATEWAY</h1><p class="muted">لوحة تحكم تجريبية — لا تستقبل أموالاً حقيقية</p>
    <div class="card"><h3>Merchant IDs</h3>{% for m in merchants %}<p><b>{{m.name}}</b><br><code>{{m.id}}</code></p>{% endfor %}</div>
    <div class="card"><h3>آخر عمليات الدفع</h3><table><tr><th>المعرف</th><th>المبلغ</th><th>الهاتف</th><th>الحالة</th><th>المرجع</th></tr>
    {% for p in payments %}<tr><td>{{p.id}}</td><td>{{p.amount/100}} {{p.currency}}</td><td>{{p.phone}}</td><td class="{{'ok' if p.status=='paid' else 'pending'}}">{{p.status}}</td><td>{{p.reference}}</td></tr>{% else %}<tr><td colspan="5">لا توجد عمليات بعد</td></tr>{% endfor %}</table></div>
    <div class="card"><h3>واجهات API</h3><p><code>POST /api/v1/payments</code> إنشاء طلب دفع</p><p><code>GET /api/v1/payments/&lt;id&gt;</code> الاستعلام عن الحالة</p><p><code>POST /sandbox/wallet-confirm/&lt;id&gt;</code> محاكاة تأكيد المحفظة</p></div>
    </div></html>"""
    return render_template_string(html, merchants=merchants, payments=payments)

@app.post("/api/v1/payments")
def create_payment():
    mid = auth_merchant()
    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    phone = str(data.get("phone", "")).strip()
    currency = str(data.get("currency", "EGP")).upper()
    if not isinstance(amount, int) or amount < 100:
        return jsonify(error="amount must be an integer in piastres, minimum 100"), 400
    if not phone or len(phone) < 8 or len(phone) > 20:
        return jsonify(error="valid phone is required"), 400
    if currency != "EGP":
        return jsonify(error="sandbox currently supports EGP only"), 400
    pid = "pay_" + secrets.token_urlsafe(12)
    ref = "SASA-" + secrets.token_hex(5).upper()
    now = datetime.now(timezone.utc).isoformat()
    with db() as con:
        con.execute("INSERT INTO payments VALUES(?,?,?,?,?,?,?,?,?)",
                    (pid, mid, amount, currency, phone, "pending", ref, now, None))
    return jsonify(id=pid, merchant_id=mid, amount=amount, currency=currency,
                   status="pending", payment_reference=ref,
                   instructions="SANDBOX ONLY: no real money is transferred.",
                   sandbox_confirmation_url=f"/sandbox/wallet-confirm/{pid}"), 201

@app.get("/api/v1/payments/<pid>")
def get_payment(pid):
    mid = auth_merchant()
    with db() as con:
        p = con.execute("SELECT * FROM payments WHERE id=? AND merchant_id=?", (pid, mid)).fetchone()
    if not p: return jsonify(error="payment not found"), 404
    return jsonify(id=p["id"], amount=p["amount"], currency=p["currency"],
                   status=p["status"], reference=p["reference"], paid_at=p["paid_at"])

@app.post("/sandbox/wallet-confirm/<pid>")
def sandbox_confirm(pid):
    # This endpoint deliberately simulates a trusted provider callback.
    with db() as con:
        p = con.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
        if not p: return jsonify(error="payment not found"), 404
        if p["status"] != "paid":
            con.execute("UPDATE payments SET status='paid', paid_at=? WHERE id=?",
                        (datetime.now(timezone.utc).isoformat(), pid))
    return jsonify(id=pid, status="paid", sandbox=True,
                   warning="SIMULATED confirmation only; do not use for real payments.")

@app.get("/health")
def health():
    return jsonify(ok=True, mode="sandbox")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
