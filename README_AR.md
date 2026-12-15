# SASA GATEWAY — نسخة تجريبية

هذه نسخة أولية تعمل محلياً وتوفر:
- لوحة تحكم تعرض التاجر وعمليات الدفع.
- Merchant ID تجريبي.
- API Key سري ينشأ أول تشغيل ويحفظ في `merchant_credentials.txt`.
- إنشاء طلب دفع عبر API.
- الاستعلام عن حالة الدفع.
- نقطة Sandbox لمحاكاة تأكيد المحفظة.

**تنبيه:** لا توجد هنا أي قناة دفع حقيقية. رابط `sandbox/wallet-confirm` يحوّل العملية إلى paid للمحاكاة فقط. لا تعرضه للعملاء ولا تستخدمه لإثبات دفع حقيقي. لا تخزن أموالاً أو بيانات بطاقات.

## التشغيل على Android / Termux

```bash
pkg update -y
pkg install python -y
pip install -r requirements.txt
python app.py
```

افتح في متصفح الهاتف:
`http://127.0.0.1:5000`

غيّر كلمة مرور الإدارة قبل أي نشر:
```bash
export SASA_ADMIN_PASSWORD='ضع-كلمة-مرور-قوية'
python app.py
```

## إنشاء طلب دفع تجريبي

استخدم بيانات التاجر من `merchant_credentials.txt`:

```bash
curl -X POST http://127.0.0.1:5000/api/v1/payments \
  -H "Content-Type: application/json" \
  -H "X-Merchant-ID: SASA-MERCHANT-001" \
  -H "X-API-Key: ضع-المفتاح-السري-هنا" \
  -d '{"amount":25000,"currency":"EGP","phone":"01000000000"}'
```

المبلغ بوحدة القرش: `25000` = `250.00 EGP`.

بعد إنشاء الطلب، خذ `id` من النتيجة ثم نفّذ محاكاة التأكيد:

```bash
curl -X POST http://127.0.0.1:5000/sandbox/wallet-confirm/ضع-payment-id
```

ثم استعلم عن العملية:
```bash
curl http://127.0.0.1:5000/api/v1/payments/ضع-payment-id \
  -H "X-Merchant-ID: SASA-MERCHANT-001" \
  -H "X-API-Key: ضع-المفتاح-السري-هنا"
```

## قبل استخدام أموال حقيقية

يلزم ربط مزود دفع مرخص يدعم المحافظ الإلكترونية في مصر، وإتمام متطلبات التحقق والتعاقد. يجب أن يأتي تأكيد الدفع من webhook موقّع من المزود، وليس من نقطة Sandbox الحالية. كما يلزم HTTPS، تخزين الأسرار في متغيرات بيئة، صلاحيات إدارة حقيقية، حماية من التكرار (idempotency)، وسجلات تدقيق قبل الإنتاج.
