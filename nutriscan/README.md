# NutriScan (core build)

**Included and working:** FastAPI backend; real food recognition and portion estimation via Claude vision (scale cues from plate, bowl, cutlery, hand);
nutrition = grams x per-100g / 100; Firebase Auth token verification; Firestore storage; optional Firebase Storage for images;
meal entries (add/edit/delete/search), daily and weekly `/report`, account + data deletion; web client with camera/gallery, manual weight and name edits, low-confidence warnings.

**Frontend v2:** login/register/forgot-password (Firebase Auth), dashboard, scanner, meal tracker, history search, weekly SVG charts, profile/settings.
**Not built yet:** Flutter/React Native app, registration/login/forgot-password UI (use Firebase client SDK to sign in and send the ID token),
charts, splash/profile/settings screens, Firestore security rules, tests.
**Caveat:** the per-100g table in `nutrition.py` is approximate. Swap in IFCT/USDA data for production. Nothing here was run against live credentials.

## Setup
1. `cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
2. Copy `.env.example` to `.env`. Add `ANTHROPIC_API_KEY`. For Firebase: create a project, enable Email/Password Auth, Firestore and Storage,
   download a service-account JSON, and set `FIREBASE_CREDENTIALS` and `FIREBASE_BUCKET`.
3. Local test without Firebase: `DEV_MODE=1`, then `uvicorn main:app --reload`.
4. Serve `web/` (`python -m http.server 5500`) and open http://localhost:5500. Camera capture needs HTTPS on phones (use ngrok or deploy).

## Firebase login
Put your web-app config in `web/firebase-config.js`, add your serving origin to `CORS_ORIGINS`, and run the backend with `DEV_MODE=0`.
