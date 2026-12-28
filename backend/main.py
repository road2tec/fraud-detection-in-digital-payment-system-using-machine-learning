"""FraudLens API. Run: python -m uvicorn main:app --app-dir backend --port 8010"""
import random, re, secrets, time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import bcrypt, jwt
from bson import ObjectId
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pymongo import MongoClient, DESCENDING
from pymongo.errors import DuplicateKeyError
import config, mailer, scoring as sc

db = MongoClient(config.MONGO_URL, serverSelectionTimeoutMS=4000, tz_aware=True)[config.DB_NAME]
now = lambda: datetime.now(timezone.utc)
hash_pw = lambda p: bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

def sync_admin():
    """backend/.env decides the admin login: a change there applies at the next start."""
    a = db.users.find_one({"role": "admin"})
    if not a:
        db.users.insert_one({"name": "Admin", "email": config.ADMIN_EMAIL, "password": hash_pw(config.ADMIN_PASSWORD), "role": "admin", "created": now()})
    elif a["email"] != config.ADMIN_EMAIL or not bcrypt.checkpw(config.ADMIN_PASSWORD.encode()[:72], a["password"].encode()):
        try: db.users.update_one({"_id": a["_id"]}, {"$set": {"email": config.ADMIN_EMAIL, "password": hash_pw(config.ADMIN_PASSWORD)}})
        except DuplicateKeyError: print("ADMIN_EMAIL in backend/.env already belongs to a normal user. The admin login was not changed.")

@asynccontextmanager
async def life(app):
    db.users.create_index("email", unique=True)
    db.transactions.create_index([("user_id", 1), ("created", -1)]); db.transactions.create_index([("action", 1), ("created", -1)])
    sync_admin()
    yield

app = FastAPI(title="FraudLens API", lifespan=life)

# ---------- accounts ----------
class Login(BaseModel):
    email: str = Field(max_length=120); password: str = Field(max_length=72)
class Register(Login):
    name: str = Field(min_length=2, max_length=60); password: str = Field(min_length=8, max_length=72)
FAILS: dict[str, list[float]] = {}

def session(res: Response, u):
    tok = jwt.encode({"sub": str(u["_id"]), "exp": now() + timedelta(hours=8)}, config.JWT_SECRET, "HS256")
    res.set_cookie("session", tok, httponly=True, samesite="strict", max_age=8 * 3600)
    return {"name": u["name"], "email": u["email"], "role": u["role"]}

def user(req: Request):
    try: u = db.users.find_one({"_id": ObjectId(jwt.decode(req.cookies.get("session", ""), config.JWT_SECRET, ["HS256"])["sub"])})
    except jwt.PyJWTError: u = None
    if not u: raise HTTPException(401, "Please log in.")
    return u

def admin(u=Depends(user)):
    if u["role"] != "admin": raise HTTPException(403, "Only an admin can open this.")
    return u

@app.post("/api/register", status_code=201)
def register(b: Register, res: Response):
    email = b.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email): raise HTTPException(422, "Enter a valid email address.")
    if len(b.password.encode()) > 72: raise HTTPException(422, "Use a shorter password.")
    u = {"name": b.name.strip(), "email": email, "password": hash_pw(b.password), "role": "user", "created": now()}
    try: db.users.insert_one(u)
    except DuplicateKeyError: raise HTTPException(409, "An account with this email already exists.")
    return session(res, u)

@app.post("/api/login")
def login(b: Login, res: Response):
    email = b.email.strip().lower(); t = time.time()
    FAILS[email] = [x for x in FAILS.get(email, []) if t - x < 300]
    if len(FAILS[email]) >= 5: raise HTTPException(429, "Too many attempts. Try again in 5 minutes.")
    u = db.users.find_one({"email": email})
    if not u or not bcrypt.checkpw(b.password.encode()[:72], u["password"].encode()):
        FAILS[email].append(t); raise HTTPException(401, "Email or password is incorrect.")
    FAILS.pop(email, None)
    return session(res, u)

@app.post("/api/logout")
def logout(res: Response): res.delete_cookie("session"); return {"ok": True}
@app.get("/api/me")
def me(u=Depends(user)): return {"name": u["name"], "email": u["email"], "role": u["role"]}

# ---------- payments ----------
class Payment(BaseModel):
    sample_id: int
    amount: float = Field(gt=0, le=50000)
    hour: int = Field(ge=0, le=23)
    ProductCD: str; card4: str; card6: str; P_emaildomain: str; R_emaildomain: str; DeviceType: str; os: str; browser: str
class Otp(BaseModel): code: str = Field(pattern=r"^\d{6}$")
class Review(BaseModel): verdict: str = Field(pattern="^(fraud|genuine)$")

def facts(r):
    return {"amount": round(float(r["TransactionAmt"]), 2), "hour": int(r["hour"]), **{k: r[k] for k in sc.EDITABLE}}

def view(t):
    return {"id": str(t["_id"]), "created": t["created"].isoformat(), **{k: t.get(k) for k in ("sample_id", "input", "score", "action", "status", "reasons", "changed", "label", "source", "review", "user_name", "latency_ms")}}

def record(row, base, s, reasons, u, source):
    a = sc.action(s); changed = facts(row) != facts(base)
    return {"user_id": u["_id"], "user_name": u["name"], "sample_id": int(base["TransactionID"]), "input": facts(row), "score": round(s, 4), "action": a,
            "status": {"approve": "approved", "verify": "waiting for OTP", "block": "blocked"}[a], "reasons": reasons, "changed": changed,
            "label": None if changed else ("fraud" if base["isFraud"] else "genuine"), "source": source, "review": None, "created": now()}

def new_code(): return {"otp": f"{secrets.randbelow(10**6):06d}", "otp_until": now() + timedelta(minutes=5), "otp_sent_at": now()}

def deliver(t, u):
    """Email the code. The code itself is never returned to the page."""
    problem = mailer.send_otp(u["email"], u["name"], t["otp"], t["input"]["amount"])
    name, _, domain = u["email"].partition("@")
    return {"otp_email": f"{name[:2]}***@{domain}", "otp_sent": not problem, "otp_problem": problem}

@app.get("/api/samples")
def samples(u=Depends(user)):
    f, g = sc.POOL[sc.POOL.isFraud == 1].sample(3), sc.POOL[sc.POOL.isFraud == 0].sample(3)
    rows = [{"id": int(r["TransactionID"]), **facts(r), "past_payments": int(r["card_prev_count"])} for r in [*f.to_dict("records"), *g.to_dict("records")]]
    random.shuffle(rows)
    return {"samples": rows, "options": {k: [v for v in sc.CATS[k]] for k in sc.EDITABLE}}

@app.post("/api/check", status_code=201)
def check(b: Payment, u=Depends(user)):
    if b.sample_id not in sc.POOL.index: raise HTTPException(404, "That sample payment was not found.")
    for k in sc.EDITABLE:
        if getattr(b, k) not in sc.CODE[k]: raise HTTPException(422, f"Unknown value for {k}.")
    base = sc.POOL.loc[b.sample_id].to_dict(); row = sc.with_changes(base, b.model_dump())
    t0 = time.perf_counter()
    s, reasons = sc.score_one(row)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    t = record(row, base, s, reasons, u, "form")
    t["latency_ms"] = latency_ms
    if t["action"] == "verify": t.update(new_code(), otp_tries=0, otp_sends=1)
    db.transactions.insert_one(t)
    return {**view(t), **(deliver(t, u) if t["action"] == "verify" else {})}

@app.post("/api/transactions/{tid}/resend")
def resend(tid: str, u=Depends(user)):
    if not ObjectId.is_valid(tid): raise HTTPException(404, "Payment not found.")
    q = {"_id": ObjectId(tid), "user_id": u["_id"], "status": "waiting for OTP"}
    # one atomic update, so quick double clicks cannot send extra emails; wrong tries are not reset
    t = db.transactions.find_one_and_update({**q, "otp_sends": {"$lt": 4}, "otp_sent_at": {"$lt": now() - timedelta(seconds=30)}},
        {"$set": new_code(), "$inc": {"otp_sends": 1}}, return_document=True)
    if t: return deliver(t, u)
    t = db.transactions.find_one(q)
    if not t: raise HTTPException(404, "This payment is not waiting for an OTP.")
    raise HTTPException(429, "No more codes for this payment. Check it again to start over." if t.get("otp_sends", 0) >= 4 else "Wait 30 seconds before asking for another code.")

@app.post("/api/transactions/{tid}/otp")
def otp(tid: str, b: Otp, u=Depends(user)):
    if not ObjectId.is_valid(tid): raise HTTPException(404, "Payment not found.")
    q = {"_id": ObjectId(tid), "user_id": u["_id"], "status": "waiting for OTP"}
    t = db.transactions.find_one_and_update(q, {"$inc": {"otp_tries": 1}}, return_document=True)
    if not t: raise HTTPException(404, "This payment is not waiting for an OTP.")
    if now() > t["otp_until"]: st = "blocked"
    elif t["otp_tries"] <= 3 and secrets.compare_digest(b.code, t["otp"]): st = "approved after OTP"
    elif t["otp_tries"] >= 3: st = "blocked"
    else: raise HTTPException(400, f"Wrong OTP. {3 - t['otp_tries']} tries left.")
    db.transactions.update_one(q, {"$set": {"status": st}, "$unset": {"otp": 1}}); t["status"] = st
    return view(t)

@app.get("/api/transactions")
def mine(u=Depends(user)): return [view(t) for t in db.transactions.find({"user_id": u["_id"], "source": "form"}).sort("created", DESCENDING).limit(100)]

# ---------- admin ----------
@app.post("/api/admin/batch", status_code=201)
def batch(u=Depends(admin)):
    """Score 200 random real test payments at their natural fraud rate."""
    done = db.transactions.distinct("sample_id", {"source": "batch"})
    p = sc.POOL[sc.POOL.natural & ~sc.POOL.TransactionID.isin(done)]
    if p.empty: raise HTTPException(409, "All 1,500 test payments are already scored. Clear the batch results to run again.")
    rows = p.sample(min(200, len(p))).to_dict("records")
    docs = [record(r, r, s, [], u, "batch") for r, s in zip(rows, sc.score(rows))]
    db.transactions.insert_many(docs); return {"scored": len(docs), "left": len(p) - len(docs)}

@app.delete("/api/admin/batch")
def clear(u=Depends(admin)): return {"removed": db.transactions.delete_many({"source": "batch"}).deleted_count}

@app.get("/api/admin/stats")
def stats(u=Depends(admin)):
    T = list(db.transactions.find({}, {"score": 1, "action": 1, "label": 1, "review": 1, "input.amount": 1, "latency_ms": 1}))
    acts = {a: [t for t in T if t["action"] == a] for a in ("approve", "verify", "block")}
    L = [t for t in T if t["label"]]; fr = [t for t in L if t["label"] == "fraud"]
    lats = [t["latency_ms"] for t in T if t.get("latency_ms") is not None]
    hist = [0] * 20
    for t in T: hist[min(19, int(t["score"] * 20))] += 1
    return {"total": len(T), "users": db.users.count_documents({"role": "user"}), "open_alerts": sum(t["review"] is None for t in acts["block"]),
            "blocked_amount": round(sum(t["input"]["amount"] for t in acts["block"]), 2),
            "actions": {k: {"count": len(v), "fraud": sum(t["label"] == "fraud" for t in v), "genuine": sum(t["label"] == "genuine" for t in v)} for k, v in acts.items()},
            "labelled": len(L), "frauds": len(fr), "frauds_stopped": sum(t["action"] != "approve" for t in fr), "histogram": hist, "limits": sc.INFO["limits"],
            "avg_latency_ms": round(sum(lats) / len(lats), 1) if lats else None, "latest_latency_ms": lats[-1] if lats else None,
            "latency_samples": len(lats), "feature_importance": sc.top_features(10)}

@app.get("/api/admin/alerts")
def alerts(state: str = "open", u=Depends(admin)):
    q = {"action": "block", "review": None if state == "open" else {"$ne": None}}
    return [view(t) for t in db.transactions.find(q).sort([("score", -1)]).limit(200)]

@app.get("/api/admin/alerts/{tid}/reasons")
def reasons(tid: str, u=Depends(admin)):
    t = db.transactions.find_one({"_id": ObjectId(tid)}) if ObjectId.is_valid(tid) else None
    if not t: raise HTTPException(404, "Alert not found.")
    return t["reasons"] or sc.score_one(sc.POOL.loc[t["sample_id"]].to_dict())[1]

@app.post("/api/admin/alerts/{tid}")
def review(tid: str, b: Review, u=Depends(admin)):
    t = db.transactions.find_one_and_update({"_id": ObjectId(tid) if ObjectId.is_valid(tid) else None, "action": "block"},
        {"$set": {"review": {"verdict": b.verdict, "by": u["name"], "at": now().isoformat()}}}, return_document=True)
    if not t: raise HTTPException(404, "Alert not found.")
    return view(t)

@app.get("/api/model")
def model(): return sc.INFO

@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
def no_api(rest: str): raise HTTPException(404, "Not found.")

DIST = config.ROOT / "frontend/dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = (DIST / path).resolve()
        return FileResponse(f if path and f.is_file() and f.is_relative_to(DIST) else DIST / "index.html")
