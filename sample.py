"""OpenAI Codex generated synthetic demonstration records for local testing."""

import secrets
from werkzeug.security import generate_password_hash


def seed(db):
    password = generate_password_hash(secrets.token_urlsafe())
    db.execute(
        "INSERT INTO room VALUES (1,'DOHA26','Doha Model UN 2026','General Assembly',1)"
    )
    delegates = [
        ("Maya Shah", None),
        ("Sam Lee", "JP"),
        ("Noor Ali", "BR"),
        ("Omar Saleh", "CA"),
        ("Mina Roy", "EG"),
        ("Aria Jones", "FR"),
        ("Alex Li", "DE"),
        ("Avery Kim", "IN"),
        ("Daniel Paul", "KE"),
        ("Ella Smith", "MX"),
        ("Dina Rao", "QA"),
        ("Hana Chen", "ZA"),
        ("Tara James", "GB"),
        ("Samir Khan", "ID"),
        ("Tess Wang", "IT"),
        ("Kai Park", "NZ"),
    ]
    for i, (name, country) in enumerate(delegates, 1):
        status = (
            "chair"
            if i == 1
            else ("absent" if i > 13 else ("voting" if i in (3, 6, 10) else "present"))
        )
        db.execute(
            "INSERT INTO member VALUES(?,1,?,?,?,?,?)",
            (i, name, name.casefold(), password, country, status),
        )
    for i, (title, kind, rule, minutes, choices) in enumerate(
        [
            (
                "Extend moderated caucus by 10 minutes",
                "Procedural",
                "Simple majority",
                55,
                "FFFAFAFFFFFA",
            ),
            (
                "Amend clause 4 on regional funding",
                "Amendment",
                "Two-thirds",
                32,
                "FFFAAFAFAFFS",
            ),
            (
                "Access to safe drinking water",
                "Resolution",
                "Simple majority",
                5,
                "FFFASFAF",
            ),
        ],
        1,
    ):
        db.execute(
            """INSERT INTO motion VALUES (?,1,?,?,?,8,datetime('now',?),
                 CASE WHEN ?<3 THEN datetime('now',?) END)""",
            (i, title, kind, rule, f"-{minutes} minutes", i, f"-{minutes-3} minutes"),
        )
        for j in range(2, 14):
            idx = (j - 3) % 12
            option = (
                {"F": "For", "A": "Against", "S": "Abstain"}[choices[idx]]
                if idx < len(choices)
                else None
            )
            db.execute(
                "INSERT INTO seat_vote VALUES(?,?,?,?,?)",
                (i, j, delegates[j - 1][1], j not in (3, 6, 10) and i != 1, option),
            )
