# Nanovate Clinic Chat

واجهة HTML/CSS/JavaScript مستقلة، مبنية بصريًا على نمط `webchat` في مستودع Nanovate المرجعي.

## التشغيل

تُخدَّم الملفات من FastAPI أو أي static server تحت نفس الـorigin الخاص بالـAPI. عند الحاجة إلى API على origin مختلف، عيّن المتغير التالي قبل تحميل `app.js`:

```html
<script>window.NANOVATE_API_BASE = "https://your-api.example";</script>
```

الواجهة تستخدم المسارات الموجودة في المشروع:

- `POST /api/v1/send_message?message=...&interaction_ids=...`
- `POST /api/v1/appointments/{id}/confirm`
- `POST /api/v1/appointments/{id}/cancel`
- `POST /api/v1/appointments/{id}/reschedule?preferred_date_time=...`

تُحفظ `interaction_ids` في `localStorage` لكل متصفح، وتظهر أدوات الموعد تلقائيًا عندما يحتوي رد المساعد على رقم حجز.
