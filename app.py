"""Quorum local reference app. OpenAI Codex generated the implementation
and tests in response to a request for MUN delegate registration and voting.
This is not a student-authored CS50 submission.
"""

import argparse
import csv
import io
import os
from pathlib import Path
import secrets
import sqlite3
from tempfile import TemporaryDirectory
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
    current_app,
    Response,
)
from werkzeug.security import check_password_hash, generate_password_hash

from rules import COUNTRIES, KINDS, LABEL, PRESENT, RULES, result

ROOT = Path(__file__).resolve().parent


def create_app(folder=None, demo=False):
    app = Flask(__name__)
    folder = Path(folder or ROOT / "instance")
    folder.mkdir(exist_ok=True, parents=True, mode=0o700)
    key = folder / "session.key"
    if not key.exists():
        with key.open("xb") as f:
            os.chmod(key, 0o600)
            f.write(secrets.token_bytes(32))
    app.config.update(
        SECRET_KEY=key.read_bytes(),
        DB=folder / "quorum.sqlite3",
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=32000,
        SESSION_COOKIE_NAME="quorum_demo" if demo else "quorum",
        DEMO=demo,
    )
    with sqlite3.connect(app.config["DB"]) as db:
        db.executescript((ROOT / "schema.sql").read_text())
        if demo:
            from sample import seed

            seed(db)
    app.jinja_env.globals.update(
        countries=COUNTRIES,
        labels=LABEL,
        kinds=KINDS,
        rules=RULES,
        present=PRESENT,
        demo=demo,
    )
    app.jinja_env.filters["flag"] = lambda x: "".join(chr(ord(c) + 127397) for c in x)
    app.teardown_appcontext(close_db)
    app.before_request(prepare)
    app.after_request(headers)
    for path, fn, method in [
        ("/", home, "GET"),
        ("/access/<mode>", access, "POST"),
        ("/logout", logout, "POST"),
        ("/room/<page>", room, "GET"),
        ("/revision", revision, "GET"),
        ("/member/<int:mid>", manage, "POST"),
        ("/start", start, "POST"),
        ("/vote/<int:vid>", vote, "POST"),
        ("/close/<int:vid>", close, "POST"),
        ("/records.csv", export, "GET"),
    ]:
        app.add_url_rule(path, view_func=fn, methods=[method])
    return app


def close_db(_error):
    if "db" in g:
        g.db.close()


def sql(query, params=()):
    return g.db.execute(query, params)


def one(query, params=()):
    return sql(query, params).fetchone()


def prepare():
    if request.endpoint == "static":
        return
    g.db = sqlite3.connect(current_app.config["DB"], timeout=8)
    g.db.row_factory = sqlite3.Row
    sql("PRAGMA foreign_keys = ON")
    if request.method == "POST":
        token = session.get("token", "")
        if not token or not secrets.compare_digest(
            token.encode(), request.form.get("token", "").encode()
        ):
            abort(400, "Session expired. Return to the home page and reload.")
        # Serialize eligibility checks, votes and closures across concurrent requests.
        sql("BEGIN IMMEDIATE")
    else:
        sql("BEGIN")
    if "token" not in session:
        session["token"] = secrets.token_urlsafe(24)
    g.me = one(
        "SELECT id,name,room,status,country FROM member WHERE id=?",
        (session.get("uid"),),
    )
    if g.me:
        g.room = one("SELECT * FROM room WHERE id=?", (g.me["room"],))
        g.rid = g.room["id"]
        g.chair = g.me["status"] == "chair"
    elif request.endpoint not in ("home", "access", "logout", "revision", None):
        return redirect("/")


def headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; frame-ancestors 'none'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; style-src 'self' 'unsafe-inline'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"
    return response


def chair(fn):
    @wraps(fn)
    def wrapped(**kwargs):
        if not g.chair:
            abort(403)
        return fn(**kwargs)

    return wrapped


def home():
    if g.me:
        return redirect("/room/floor")
    code = request.args.get("code", "")[:6].upper()
    tab = request.args.get("tab", "join" if code else "login")
    return render_template(
        "access.html",
        mode=tab if tab in ("login", "join", "create") else "login",
        code=code,
    )


def field(key, limit):
    value = " ".join(request.form.get(key, "").split())
    if not value or len(value) > limit:
        raise ValueError(f"Enter a valid {key} of up to {limit} characters.")
    return value


def sign_in(uid):
    session.clear()
    session.update(uid=uid, token=secrets.token_urlsafe(24))
    return redirect("/room/floor")


def access(mode):
    if g.me:
        return redirect("/room/floor")
    if current_app.config["DEMO"] and mode in ("demo-chair", "demo-delegate"):
        uid = 1 if mode == "demo-chair" else 2
        if not one("SELECT 1 FROM member WHERE id=?", (uid,)):
            flash("Restart demo mode to reset the sample accounts.")
            return redirect("/")
        return sign_in(uid)
    if mode not in ("login", "join", "create"):
        abort(404)
    try:
        name = field("name", 48)
        password = request.form.get("password", "")
        if not 10 <= len(password) <= 128:
            raise ValueError("Use a passphrase with 10 to 128 characters.")
        if mode == "create":
            code = "".join(
                secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6)
            )
            rid = sql(
                "INSERT INTO room(code,conference,committee) VALUES (?,?,?)",
                (code, field("conference", 72), field("committee", 80)),
            ).lastrowid
            country, status = None, "chair"
        else:
            r = one("SELECT id FROM room WHERE code=?", (field("code", 6).upper(),))
            if mode == "login":
                user = r and one(
                    "SELECT * FROM member WHERE room=? AND handle=?",
                    (r["id"], name.casefold()),
                )
                if not user or not check_password_hash(user["password"], password):
                    raise ValueError("Check your room code, name and passphrase.")
                return sign_in(user["id"])
            if not r:
                raise ValueError("Room code not found. Check with your chair.")
            rid, status, country = r["id"], "pending", field("country", 2)
            if country not in COUNTRIES:
                raise ValueError("Select a delegation.")
            if one(
                "SELECT 1 FROM member WHERE room=? AND country=? AND status!='pending'",
                (rid, country),
            ):
                raise ValueError("That delegation is already assigned. Choose another.")
        uid = sql(
            "INSERT INTO member(room,name,handle,password,country,status) VALUES (?,?,?,?,?,?)",
            (
                rid,
                name,
                name.casefold(),
                generate_password_hash(password),
                country,
                status,
            ),
        ).lastrowid
        sql("UPDATE room SET revision=revision+1 WHERE id=?", (rid,))
        g.db.commit()
        return sign_in(uid)
    except (ValueError, sqlite3.IntegrityError) as err:
        flash(
            str(err)
            if isinstance(err, ValueError)
            else "Name already registered. Try signing in or use a distinct name."
        )
        return render_template(
            "access.html", mode=mode, code=request.form.get("code", "")
        )


def logout():
    session.clear()
    return redirect("/")


def revision():
    return {
        "revision": g.room["revision"] if g.me else -1,
        "uid": g.me["id"] if g.me else None,
    }


def active():
    return one("SELECT * FROM motion WHERE room=? AND closed IS NULL", (g.rid,))


def history():
    rows = sql(
        """SELECT m.*, count(*) AS eligible, count(s.choice) AS cast_count,
        sum(CASE WHEN s.choice='For' THEN 1 ELSE 0 END) AS yes,
        sum(CASE WHEN s.choice='Against' THEN 1 ELSE 0 END) AS no,
        sum(CASE WHEN s.choice='Abstain' THEN 1 ELSE 0 END) AS abstentions
        FROM motion m JOIN seat_vote s ON s.motion=m.id
        WHERE m.room=? AND m.closed IS NOT NULL GROUP BY m.id ORDER BY m.id DESC""",
        (g.rid,),
    )
    return [
        dict(
            row,
            outcome=result(
                row["rule"], row["quorum"], row["yes"], row["no"], row["abstentions"]
            ),
        )
        for row in rows
    ]


def roster():
    rows = sql(
        "SELECT id,name,country,status FROM member WHERE room=? AND status!='chair'",
        (g.rid,),
    )
    return sorted(
        rows, key=lambda r: (r["status"] != "pending", COUNTRIES[r["country"]])
    )


def room(page):
    if page not in ("floor", "delegates", "records"):
        abort(404)
    if g.me["status"] == "pending":
        return render_template("pending.html", page="pending")
    all_members = roster()
    members = [m for m in all_members if m["status"] != "pending"]
    requests = [m for m in all_members if m["status"] == "pending"] if g.chair else []
    checked = sum(m["status"] in PRESENT for m in members)
    motion = active()
    seats = {}
    if motion:
        for row in sql(
            "SELECT member,abstain,choice IS NOT NULL AS voted FROM seat_vote WHERE motion=?",
            (motion["id"],),
        ):
            seats[row["member"]] = row
    return render_template(
        "room.html",
        page=page,
        members=members,
        requests=requests,
        checked=checked,
        quorum=len(members) // 2 + 1,
        motion=motion,
        seats=seats,
        count=sum(s["voted"] for s in seats.values()),
        records=history(),
        invite=url_for("home", code=g.room["code"], _external=True),
    )


def finish(message, page="floor", save=False):
    if save:
        sql("UPDATE room SET revision=revision+1 WHERE id=?", (g.rid,))
        g.db.commit()
    flash(message, "ok" if save else "error")
    return redirect("/room/" + page)


@chair
def manage(mid):
    member = one(
        "SELECT * FROM member WHERE room=? AND id=? AND status!='chair'", (g.rid, mid)
    )
    if not member:
        return finish("This registration is no longer available.", "delegates")
    action = request.form.get("action")
    pending = member["status"] == "pending"
    if active() and not (pending and action == "remove"):
        return finish("Close voting before changing the roll.", "delegates")
    if action == "remove":
        sql("DELETE FROM member WHERE id=?", (mid,))
        return finish("Registration removed.", "delegates", True)
    if pending and action == "approve":
        action = "absent"
    elif pending or action not in (*PRESENT, "absent"):
        abort(400)
    try:
        sql("UPDATE member SET status=? WHERE id=?", (action, mid))
    except sqlite3.IntegrityError:
        return finish("Another delegate already holds that seat.", "delegates")
    return finish(
        (
            "Approved. Mark attendance when the delegate arrives."
            if pending
            else "Roll call updated."
        ),
        "delegates",
        True,
    )


@chair
def start():
    if active():
        return finish("Voting is already open.")
    try:
        title = field("title", 120)
        rule, kind = field("rule", 20), field("kind", 20)
    except ValueError as err:
        return finish(str(err))
    if kind not in KINDS or rule not in RULES:
        abort(400)
    members = [m for m in roster() if m["status"] != "pending"]
    required = len(members) // 2 + 1
    voters = [m for m in members if m["status"] in PRESENT]
    if len(voters) < required:
        return finish(
            f"Mark at least {required} delegates present before opening a vote.",
            "delegates",
        )
    vid = sql(
        "INSERT INTO motion(room,title,kind,rule,quorum) VALUES(?,?,?,?,?)",
        (g.rid, title, kind, rule, required),
    ).lastrowid
    g.db.executemany(
        "INSERT INTO seat_vote(motion,member,country,abstain) VALUES(?,?,?,?)",
        [
            (
                vid,
                m["id"],
                m["country"],
                kind != "Procedural" and m["status"] == "present",
            )
            for m in voters
        ],
    )
    return finish("Voting is open.", save=True)


def vote(vid):
    if g.chair or g.me["status"] not in PRESENT:
        abort(403)
    current = active()
    if not current or current["id"] != vid:
        return finish("This vote has closed.")
    choice = request.form.get("choice")
    if choice not in ("For", "Against", "Abstain"):
        abort(400)
    updated = sql(
        """UPDATE seat_vote SET choice=? WHERE motion=? AND member=? AND choice IS NULL
                   AND (abstain=1 OR ?!='Abstain')""",
        (choice, vid, g.me["id"], choice),
    )
    if not updated.rowcount:
        return finish("Vote already recorded or option unavailable.")
    return finish("Ballot recorded. Your vote is final.", save=True)


@chair
def close(vid):
    updated = sql(
        "UPDATE motion SET closed=CURRENT_TIMESTAMP WHERE id=? AND room=? AND closed IS NULL",
        (vid, g.rid),
    )
    if not updated.rowcount:
        return finish("No matching open vote.")
    return finish("Vote closed. Results are now published.", "records", True)


@chair
def export():
    stream = io.StringIO()
    out = csv.writer(stream)
    out.writerow(
        [
            "Title",
            "Type",
            "Rule",
            "Closed UTC",
            "Quorum",
            "Eligible",
            "Cast",
            "For",
            "Against",
            "Abstain",
            "Result",
        ]
    )
    for r in history():
        title = r["title"]
        if title.startswith(("=", "+", "-", "@")):
            title = "'" + title
        out.writerow(
            [
                title,
                r["kind"],
                r["rule"],
                r["closed"],
                r["quorum"],
                r["eligible"],
                r["cast_count"],
                r["yes"],
                r["no"],
                r["abstentions"],
                r["outcome"],
            ]
        )
    return Response(
        stream.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=quorum-results.csv"},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use disposable sample data with two test accounts",
    )
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    if args.demo:
        with TemporaryDirectory() as folder:
            create_app(folder, True).run(port=args.port)
    else:
        create_app().run(port=args.port)
