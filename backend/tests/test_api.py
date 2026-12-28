import os, sys
from pathlib import Path
os.environ["SMTP_USER"] = os.environ["SMTP_PASSWORD"] = ""      # tests never send real email
os.environ["DB_NAME"] = "fraudlens_test"                         # never touches the real database
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pytest
from fastapi.testclient import TestClient
import config, main, scoring as sc

@pytest.fixture(scope="module")
def app():
    assert main.db.name == "fraudlens_test"
    main.db.client.drop_database("fraudlens_test")
    with TestClient(main.app): yield main.app
    main.db.client.drop_database("fraudlens_test")

@pytest.fixture(scope="module")
def user(app):
    c = TestClient(app); r = c.post("/api/register", json={"name": "Test User", "email": "t@example.test", "password": "test-pass-123"})
    assert r.status_code == 201 and r.json()["role"] == "user"; return c

@pytest.fixture(scope="module")
def adm(app):
    c = TestClient(app); assert c.post("/api/login", json={"email": config.ADMIN_EMAIL, "password": config.ADMIN_PASSWORD}).status_code == 200; return c

def form(row, **k): return {"sample_id": int(row["TransactionID"]), **main.facts(row), **k}
def pick(lo, hi): p = sc.POOL[(sc.POOL.saved_score >= lo) & (sc.POOL.saved_score < hi)]; return p.iloc[0].to_dict()

def test_scores_match_training():
    rows = sc.POOL.to_dict("records")
    assert np.allclose(sc.score(rows), sc.POOL.saved_score, atol=1e-5)
def test_unchanged_form_gives_same_score():
    for r in sc.POOL.sample(150, random_state=1).to_dict("records"):
        assert abs(sc.score([sc.with_changes(r, {k: v for k, v in form(r).items()})])[0] - r["saved_score"]) < 1e-5
def test_reasons_sum_to_score():
    r = pick(.7, 1); s, _ = sc.score_one(r); c = sc.BOOSTER.predict(sc.matrix([r]), pred_contribs=True)[0].sum()
    assert abs(1 / (1 + np.exp(-c)) - s) < 1e-3
def test_amount_edit_changes_dependent_inputs():
    r = pick(0, .1); r["amt_vs_card_avg"] = 2.0; n = sc.with_changes(r, {"amount": r["TransactionAmt"] * 3})
    assert n["amt_vs_card_avg"] == pytest.approx(6) and n["amt_log"] == pytest.approx(np.log1p(r["TransactionAmt"] * 3))
def test_login_needed(app):
    c = TestClient(app)
    for p in ("/api/samples", "/api/transactions", "/api/admin/stats"): assert c.get(p).status_code == 401
def test_user_cannot_use_admin(user):
    assert user.get("/api/admin/stats").status_code == 403 and user.post("/api/admin/batch").status_code == 403
def test_register_rules(app):
    c = TestClient(app); b = {"name": "Test User", "email": "t@example.test", "password": "test-pass-123"}
    assert c.post("/api/register", json=b).status_code == 409
    assert c.post("/api/register", json={**b, "email": "bad"}).status_code == 422
    assert c.post("/api/register", json={**b, "email": "x@example.test", "password": "short"}).status_code == 422
def saved_otp(r): return main.db.transactions.find_one({"_id": main.ObjectId(r["id"])})["otp"]
def test_three_actions_and_otp(user):
    r = user.post("/api/check", json=form(pick(0, .05))).json(); assert r["status"] == "approved" and r["label"] and isinstance(r.get("latency_ms"), (int, float))
    r = user.post("/api/check", json=form(pick(.7, 1))).json(); assert r["status"] == "blocked"
    v = pick(.2, .6); r = user.post("/api/check", json=form(v)).json(); assert r["status"] == "waiting for OTP" and r["otp_problem"] == "setup"
    real = saved_otp(r); assert "demo_otp" not in r and "otp" not in r
    u = f"/api/transactions/{r['id']}/otp"; wrong = "000000" if real != "000000" else "111111"
    assert user.post(u, json={"code": wrong}).status_code == 400
    assert user.post(u, json={"code": real}).json()["status"] == "approved after OTP"
    assert user.post(u, json={"code": real}).status_code == 404
    r = user.post("/api/check", json=form(v)).json(); u = f"/api/transactions/{r['id']}/otp"; wrong = "000000" if saved_otp(r) != "000000" else "111111"
    assert [user.post(u, json={"code": wrong}).status_code for _ in range(3)] == [400, 400, 200]
    h = user.get("/api/transactions").json(); assert len(h) == 4 and h[0]["status"] == "blocked" and "otp" not in h[0]
def test_email_otp(app, monkeypatch):
    sent = []
    class Fake:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def login(self, *a): pass
        def send_message(self, m): sent.append(m)
    monkeypatch.setattr(config, "SMTP_USER", "sender@example.com"); monkeypatch.setattr(config, "SMTP_PASSWORD", "x")
    monkeypatch.setattr(main.mailer.smtplib, "SMTP_SSL", Fake)
    c = TestClient(app); c.post("/api/register", json={"name": "Mail User", "email": "mailuser@example.com", "password": "test-pass-123"})
    r = c.post("/api/check", json=form(pick(.2, .6))).json(); u = f"/api/transactions/{r['id']}"
    assert "demo_otp" not in r and r["otp_sent"] and r["otp_email"] == "ma***@example.com" and sent[0]["To"] == "mailuser@example.com"
    code = lambda m: main.re.search(r"code is (\d{6})", m.get_content())[1]
    assert code(sent[0]) not in str(r) and c.post(u + "/resend").status_code == 429 and len(sent) == 1
    main.db.transactions.update_one({"_id": main.ObjectId(r["id"])}, {"$set": {"otp_sent_at": main.now() - main.timedelta(seconds=31)}})
    assert c.post(u + "/resend").json()["otp_sent"] and len(sent) == 2
    assert c.post(u + "/otp", json={"code": code(sent[1])}).json()["status"] == "approved after OTP"
    def refuse(self, *a): raise main.mailer.smtplib.SMTPAuthenticationError(535, b"bad")
    monkeypatch.setattr(Fake, "login", refuse)
    r = c.post("/api/check", json=form(pick(.2, .6))).json(); assert r["otp_sent"] is False and r["otp_problem"] == "login" and "demo_otp" not in r
    main.db.transactions.delete_many({"user_name": "Mail User"})
def test_bad_input(user):
    f = form(pick(0, .05))
    assert user.post("/api/check", json={**f, "amount": -5}).status_code == 422
    assert user.post("/api/check", json={**f, "card4": "nope"}).status_code == 422
    assert user.post("/api/check", json={**f, "sample_id": 1}).status_code == 404
def test_admin_flow(adm):
    assert adm.post("/api/admin/batch").json()["scored"] == 200
    s = adm.get("/api/admin/stats").json(); assert s["total"] == 204 == sum(s["histogram"]) and len(s["feature_importance"]) == 10 and s["avg_latency_ms"] is not None
    a = adm.get("/api/admin/alerts").json(); assert a and len(a) == s["open_alerts"]
    assert adm.get(f"/api/admin/alerts/{a[0]['id']}/reasons").json()
    assert adm.post(f"/api/admin/alerts/{a[0]['id']}", json={"verdict": "fraud"}).json()["review"]["verdict"] == "fraud"
    assert len(adm.get("/api/admin/alerts").json()) == len(a) - 1
    assert adm.delete("/api/admin/batch").json()["removed"] == 200
def test_env_controls_admin_login(app, monkeypatch):
    c = TestClient(app); old = {"email": config.ADMIN_EMAIL, "password": config.ADMIN_PASSWORD}; new = {"email": "boss@example.test", "password": "changed-pass-1"}
    with monkeypatch.context() as m:
        m.setattr(config, "ADMIN_EMAIL", new["email"]); m.setattr(config, "ADMIN_PASSWORD", new["password"]); main.sync_admin()
        assert c.post("/api/login", json=new).json()["role"] == "admin" and c.post("/api/login", json=old).status_code == 401
        m.setattr(config, "ADMIN_EMAIL", "t@example.test"); main.sync_admin()        # taken by a normal user
        assert c.post("/api/login", json=new).status_code == 200
    main.sync_admin(); assert c.post("/api/login", json=old).status_code == 200
def test_login_lockout(app):
    c = TestClient(app); b = {"email": "nobody@example.test", "password": "wrong-pass"}
    assert [c.post("/api/login", json=b).status_code for _ in range(6)] == [401] * 5 + [429]
