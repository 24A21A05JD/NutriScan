
import json
import os
import uuid
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

import nutrition

load_dotenv()

DEV = os.getenv("DEV_MODE") == "1"

app = FastAPI(title="NutriScan API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "").split(","),
    allow_methods=["*"],
    allow_headers=["*"]
)

ai = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

db = bucket = fb_auth = None
MEM = []

if not DEV:
    import firebase_admin
    from firebase_admin import auth as fb_auth
    from firebase_admin import credentials, firestore, storage

    firebase_admin.initialize_app(
        credentials.Certificate(os.environ["FIREBASE_CREDENTIALS"]),
        {"storageBucket": os.getenv("FIREBASE_BUCKET")}
    )

    db = firestore.client()
    bucket = storage.bucket() if os.getenv("FIREBASE_BUCKET") else None


def user(authorization: str = Header(default="")):
    if DEV:
        return "dev-user"

    try:
        return fb_auth.verify_id_token(
            authorization.removeprefix("Bearer ")
        )["uid"]
    except Exception:
        raise HTTPException(401, "Invalid or missing Firebase ID token")


PROMPT = f"""You are a food-portion estimator. Identify every distinct food item in the photo.

Use plate size, cutlery, hands, katori/bowl size or any visible reference object to judge scale.
Prefer these canonical names when they fit: {", ".join(nutrition.PER_100G)}.

Reply with JSON only:
{{"items":[{{"name":"food name","grams":100,"confidence":0.8,
"reference":"visible reference or none",
"per100g":{{"calories":n,"protein":n,"carbs":n,"fat":n,"fiber":n}}}}]}}

For EVERY food item, always return per100g with all five numeric fields:
calories, protein, carbs, fat, fiber.
Never omit per100g, even for canonical food names.
Use reasonable approximate values per 100 grams.
Grams is an ESTIMATE of cooked weight.
If no food is visible return {{"items":[]}}.
"""


@app.post("/scan")
async def scan(image: UploadFile = File(...), uid: str = Depends(user)):
    raw = await image.read()

    if len(raw) > 20_000_000 or image.content_type not in (
        "image/jpeg", "image/png", "image/webp"
    ):
        raise HTTPException(400, "Send a JPEG/PNG/WebP under 20 MB")

    try:
        response = ai.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=[
                types.Part.from_bytes(
                    data=raw,
                    mime_type=image.content_type
                ),
                PROMPT
            ],
            config={
                "response_mime_type": "application/json"
            }
        )

        items = json.loads(response.text)["items"]

    except Exception as e:
        raise HTTPException(502, f"Recognition failed: {e}")

    out = []

    for it in items:
        known = nutrition.lookup(it["name"])

        p = known or tuple(
            it.get("per100g", {}).get(k, 0)
            for k in nutrition.KEYS
        )

        conf = float(it.get("confidence", 0))

        grams = float(it.get("grams", 0))

        if grams <= 0 or len(p) != 5:
            continue

        out.append({
            "name": it["name"],
            "grams": round(grams),
            "confidence": conf,
            "reference": it.get("reference", "none"),
            "per100g": list(p),
            "source": "table" if known else "ai_estimate",
            "low_confidence": (
                conf < 0.6 or it.get("reference", "none") == "none"
            ),
            "nutrition": nutrition.compute(p, grams)
        })

    image_url = None

    if bucket and out:
        blob = bucket.blob(
            f"scans/{uid}/{uuid.uuid4()}.jpg"
        )
        blob.upload_from_string(raw, image.content_type)
        image_url = blob.name

    return {
        "items": out,
        "image_path": image_url,
        "disclaimer": (
            "Weights are visual estimates, not measurements. "
            "Edit them if you know better."
        )
    }


class Entry(BaseModel):
    name: str
    grams: float
    per100g: list[float]
    meal: str
    image_path: str | None = None


@app.post("/entries")
def add(e: Entry, uid: str = Depends(user)):
    if e.meal not in ("breakfast", "lunch", "dinner", "snack") or len(e.per100g) != 5:
        raise HTTPException(400, "Bad meal or per100g")

    d = {
        **e.model_dump(),
        "uid": uid,
        "nutrition": nutrition.compute(e.per100g, e.grams),
        "ts": datetime.now(timezone.utc).isoformat()
    }

    if DEV:
        d["id"] = str(uuid.uuid4())
        MEM.append(d)
        return d

    ref = db.collection("entries").document()
    d["id"] = ref.id
    ref.set(d)
    return d


@app.get("/entries")
def history(
    date: str | None = None,
    q: str | None = None,
    uid: str = Depends(user)
):
    if DEV:
        rows = [x for x in MEM if x["uid"] == uid]
    else:
        rows = [
            d.to_dict()
            for d in db.collection("entries").where("uid", "==", uid).stream()
        ]

    rows.sort(key=lambda x: x["ts"], reverse=True)

    if date:
        rows = [r for r in rows if r["ts"].startswith(date)]

    if q:
        rows = [r for r in rows if q.lower() in r["name"].lower()]

    return rows


@app.patch("/entries/{eid}")
def edit(eid: str, grams: float, uid: str = Depends(user)):
    if DEV:
        for r in MEM:
            if r["id"] == eid and r["uid"] == uid:
                r["grams"] = grams
                r["nutrition"] = nutrition.compute(r["per100g"], grams)
                return r

        raise HTTPException(404)

    ref = db.collection("entries").document(eid)
    s = ref.get()

    if not s.exists or s.to_dict()["uid"] != uid:
        raise HTTPException(404)

    ref.update({
        "grams": grams,
        "nutrition": nutrition.compute(s.to_dict()["per100g"], grams)
    })

    return ref.get().to_dict()


@app.delete("/entries/{eid}")
def delete(eid: str, uid: str = Depends(user)):
    if DEV:
        MEM[:] = [
            r for r in MEM
            if not (r["id"] == eid and r["uid"] == uid)
        ]
        return {"ok": True}

    ref = db.collection("entries").document(eid)
    s = ref.get()

    if s.exists and s.to_dict()["uid"] == uid:
        ref.delete()

    return {"ok": True}


@app.get("/report")
def report(days: int = 7, uid: str = Depends(user)):
    tot = {}

    ist = timezone(timedelta(hours=5, minutes=30))

    for r in history(uid=uid):
        ts = datetime.fromisoformat(
            r["ts"].replace("Z", "+00:00")
        )

        day_key = ts.astimezone(ist).date().isoformat()

        day = tot.setdefault(
            day_key,
            dict.fromkeys(nutrition.KEYS, 0)
        )

        for k in nutrition.KEYS:
            day[k] = round(
                day[k] + r["nutrition"][k], 1
            )

    return dict(sorted(tot.items(), reverse=True)[:days])


@app.delete("/account")
def wipe(uid: str = Depends(user)):
    if DEV:
        MEM[:] = [r for r in MEM if r["uid"] != uid]
        return {"ok": True}

    for d in db.collection("entries").where("uid", "==", uid).stream():
        d.reference.delete()

    if bucket:
        for b in bucket.list_blobs(prefix=f"scans/{uid}/"):
            b.delete()

    fb_auth.delete_user(uid)

    return {"ok": True}
