# Califnco WaterCare — Round 1 implementation

Python-first Flask application based on all three pages of the Califnco assignment. It includes a responsive customer/dealer/admin web app, a seeded 50+ item catalog, SQLite local mode, order/service workflows, optional Firebase/FCM, Razorpay test-order API, OSM address picker, SMTP/TextBee notifications, AI social-post generation, scheduled publishing hooks, and WAHA connectivity checks.

> **Honest integration note:** Source code cannot create third-party accounts, issue API credentials, approve Meta permissions, publish a Vercel deployment, or produce a signed Android release without the owner's accounts/build environment. Optional providers activate only after you add your own credentials in `.env`. The local fallback must not be represented as a real payment, AI image, push delivery, or Instagram post.

## Run in VS Code (Windows)

1. Extract the ZIP and open the `califnco_project` folder in VS Code.
2. Open **Terminal → New Terminal**.
3. Run:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
copy .env.example .env
py app.py
```

4. Open http://127.0.0.1:5000

If `py` is unavailable, use `python` instead. Keep the terminal running while testing.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Customer | customer@demo.com | demo123 |
| Dealer | dealer@demo.com | demo123 |
| Admin | admin@demo.com | admin123 |

These are demonstration credentials. Change them and the `SECRET_KEY` before any public deployment. Local demo account passwords in the starter database are not production-grade; do not expose the demo database publicly.

## Assignment coverage

### Mobile/e-commerce (75 points)
- 50+ seeded items across purifiers, dispensers, pumps, membranes, filters, UV lamps and spares.
- Customer and dealer roles, cart, order placement, order history, wholesale prices and multi-quantity dealer orders.
- Admin order dashboard, dealer approval/rejection and service request status desk.
- Customer profile, saved address, OpenStreetMap/Leaflet map picker, responsive UI and installable PWA manifest.
- Optional Firestore order sync and FCM push sending through Firebase Admin SDK when a service-account JSON is configured. Local in-app notifications work without Firebase.
- Razorpay test order creation and signature-verification endpoints under `/api/razorpay/order` and `/api/razorpay/verify`. They are not automatically wired into the existing demo checkout form; test them via an authenticated API client or integrate the Checkout.js UI before claiming completed payment checkout.
- Optional SMTP email and TextBee SMS delivery after an order is placed.

**Android note:** The responsive PWA can be installed from a supported Android browser, but it is not the native Android APK requested by the PDF. `android/README.md` gives the WebView packaging requirements. A signed APK/AAB must be built with Android Studio/Gradle and tested on a real device. Do not claim an APK is included.

**Firebase Auth note:** The local demo uses Flask session login. Firestore/FCM server integration is optional; Firebase Authentication client sign-in is not substituted for the local demo login. For strict scoring, complete Firebase Auth UI wiring against your own Firebase project before submission.

### AI automation (25 points)
- Daily scheduler uses Asia/Kolkata by default (09:00) when the process is running and `ENABLE_SCHEDULER=1`.
- Groq API generates caption/hashtags when `GROQ_API_KEY` is set.
- Hugging Face Inference API generates a square product image when `HF_TOKEN` is set and the selected model is available to your account.
- Meta Graph API publishes only when token, Instagram professional account ID and a publicly reachable image URL are configured. The account must have the required Meta permissions.
- Without AI credentials the project creates a clearly labelled local SVG fallback; that is not AI image generation.
- Scheduler is for a single always-on process. On serverless hosts such as Vercel, use an external cron service to call a protected automation endpoint; do not run multiple in-process schedulers.

### Bonus
- WAHA API connectivity configuration and session status endpoint are included. Actual WhatsApp Status publishing is not implemented as a turnkey flow; WAHA deployments differ by version and WhatsApp Status support. Use a secondary number as the assignment specifies and verify the installed WAHA version/API before enabling it.
- PWA installation support and responsive interface included. Advanced referral program and polished native animation/lightbox are not complete.

## Configure optional integrations

1. Copy `.env.example` to `.env` and fill only the providers you actually created.
2. Never commit `.env`, service-account JSON, API tokens, or payment secrets.
3. Restart `py app.py` after editing `.env`.
4. Admin integration readiness endpoint: `GET /api/integrations/status` while logged in as admin.

### Firebase
- Create a Firebase project on the Spark plan.
- Enable Firestore and Cloud Messaging.
- Create a service account key and save it as `serviceAccountKey.json` in the project root (keep it private).
- Set `GOOGLE_APPLICATION_CREDENTIALS=serviceAccountKey.json` and `FIREBASE_PROJECT_ID`.
- Order creation attempts to sync an order document and send FCM to registered tokens. A client app still needs to request notification permission and register its FCM token using `POST /api/register-device`.
- Firebase Auth sign-in still needs client-side wiring; local demo authentication remains separate.

### Razorpay
- Use test keys only (`rzp_test_...`). Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`.
- Authenticated `POST /api/razorpay/order` JSON: `{"amount": 100}` (rupees).
- Open Razorpay Checkout on the client with returned `key_id`, `order_id`, `amount`, then POST the returned `razorpay_order_id`, `razorpay_payment_id`, and `razorpay_signature` to `/api/razorpay/verify`.
- Do not claim payment was successful unless signature verification returns `ok: true`. Do not use live keys for this assignment demo.

### Email / SMS
- SMTP: set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`.
- TextBee: set `TEXTBEE_API_KEY` and `TEXTBEE_DEVICE_ID`; ensure the TextBee gateway phone is connected and permitted to send SMS.

### AI + Instagram
- Set `GROQ_API_KEY` for AI caption generation.
- Set `HF_TOKEN` and optionally `HF_IMAGE_ENDPOINT` for AI image generation. Model availability/rate limits depend on Hugging Face account and provider.
- Use an Instagram professional account linked to a Facebook Page. Configure Meta Graph API token, account ID, and public image base URL. The generated image must be reachable by Meta over public HTTPS.
- Keep one scheduler worker only. Configure `POST_HOUR` and `POST_MINUTE` in 24-hour local time.

### WhatsApp bonus
- Run WAHA locally with Docker, set `WAHA_URL` and `WAHA_API_KEY`, then pair a secondary number using WAHA's documented session flow. Current project exposes a connectivity/session check only, not a claim of successful Status publication.

## Deployment cautions

- Vercel config is included as a deployment starting point, but SQLite files are ephemeral on serverless functions. For a real public deployment use an external persistent database (e.g. Firebase/Firestore or managed PostgreSQL), configure all environment variables in Vercel, and run daily automation with an external cron. The included Vercel config alone does not make Firebase, Meta, Razorpay or email credentials appear automatically.
- Set a strong `SECRET_KEY`, `COOKIE_SECURE=1`, HTTPS, production admin credentials, CSRF protection, rate limiting, secure password migration and database backups before public launch. This demo should not be exposed publicly as-is.
- The PDF asks for a 2:40–3:00 live screen recording showing mobile app, admin and Firestore sync, address map, Razorpay test payment, notifications, dealer approval/wholesale order, and scheduled Instagram post. Record only flows that have actually been configured and verified live.

## Useful checks

- `GET /health` returns application status and seeded product count.
- `GET /api/integrations/status` (admin login) shows which provider credentials are present.
- `GET /automation` (admin login) shows generated post history.

## Project layout

- `app.py` — Flask app and local e-commerce workflows.
- `extended.py` — profile/address map, dealer decisions, service desk, daily AI job and scheduler.
- `integrations.py` — optional Razorpay, Firebase token registration, email/SMS test and WAHA checks.
- `api/index.py`, `vercel.json` — Vercel entry point template.
- `android/README.md` — Android packaging instructions.
- `.env.example` — safe configuration template (no real credentials).
