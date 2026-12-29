# Quorum | Model United Nations

Quorum is a local web application for a classroom Model United Nations committee. A chair creates a room, approves delegate registrations, marks attendance and runs a vote. Delegates can review the motion, cast one ballot per approved seat and inspect the final tally. Two browser sessions on the same computer are enough to try the entire workflow.

**Project scope:** Quorum is an AI-generated reference implementation of a Model United Nations management platform, designed for local testing and further development. It is not an independently completed CS50x submission.

## Try it

Use Python 3.11 or newer with pip. The reference was tested with Python 3.12. Unzip the whole archive first. The first installation needs an internet connection. Subsequent runs can work offline using the installed dependencies and local assets.

On Windows, open the extracted quorum folder and double-click **demo.bat**, or run these commands in PowerShell inside the folder.

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py --demo
```

On macOS or Linux, open a terminal in the extracted quorum folder.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py --demo
```

Visit **http://127.0.0.1:5000/** in a current browser with JavaScript enabled. If the port is occupied, append `--port 8000` to the last command and visit http://127.0.0.1:8000/ instead. Keep the terminal open. Ctrl+C stops the server.

1. Select **Chair demo**. The fictional committee begins with 15 approved seats, 12 present, eight ballots in and two previous decisions.
2. Open the same URL in a private window or another browser profile. Select **Delegate demo** to represent Japan. Ordinary tabs share the same login.
3. Vote on the water resolution and confirm. The chair sees the ninth ballot arrive after a short delay. Close the vote as chair, expand the result and export the records to CSV.
4. Use **Delegates** to change roll call and return to **Floor** for a fresh vote. Restarting demo mode resets everything, including rooms created during the demonstration.

## Run a persistent committee

Run the same Python command without `--demo`. Select **Create room**. Save the chair's exact name, passphrase and six-character room code. A delegate can use **Join room** with the code or follow the invitation link in another browser profile. Choose a unique name or alias, a passphrase and a delegation. Registration goes to the chair's queue. Approval starts a delegate as absent. Mark the delegate present and click Save before opening a vote. To return, use **Sign in** with the original credentials. Accounts are scoped to their room.

## Rules used here

These are example conference rules. Conferences can differ. Each room has one chair and one approved seat per country or territory. A strict majority of approved seats must be present to open a vote. The same number must submit ballots for a valid result. A motion freezes the roll until it closes. New requests may queue in the meantime. The chair does not vote.

Delegates marked Present may abstain on amendments and resolutions. Those marked Present & voting must choose For or Against. Procedural votes exclude abstentions for everyone. Abstentions count toward quorum. Only For and Against determine the majority. A tie fails a simple majority. A two-thirds threshold accepts exactly two out of three decisive votes in favor. With quorum but no decisive votes the outcome is No decision. Closing early can produce No quorum. Uncast ballots remain distinct from abstentions.

## Design and files

- **app.py** defines the Flask application, sign-in, registration and chair-only actions, ballot handling, room updates, CSV export and local startup. Werkzeug hashes passphrases. Mutating forms require a session token. SQLite transactions serialize voting and closing so that each write sees the latest committed state.
- **schema.sql** defines rooms, members, motions and ballot snapshots. Unique constraints prevent two active motions or duplicate approved seats in one committee. The ballot snapshot preserves the original electorate even if someone leaves later. A conditional update accepts a choice only when the stored ballot is still empty.
- **rules.py** holds country labels, attendance choices and vote calculations. Integer comparisons avoid a rounding error at the two-thirds boundary. **sample.py** inserts fictional data only for the temporary demo.
- **templates/base.html** contains navigation, account controls and shared markup. **access.html** handles registration and login, **pending.html** shows a waiting screen, and **room.html** renders the floor, roster and records.
- **static/room.js** checks for a changed room revision roughly every 3.5 seconds, handles dialogs, confirms choices and filters records. It defers refreshes during edits. **static/style.css** handles the responsive layout. **static/orbit.webp** uses public-domain Natural Earth geography. The bundled Inter fonts include their license in **static/OFL.txt**.
- **requirements.txt** pins the top-level runtime packages. **demo.bat** prepares an isolated Windows environment and launches the temporary demo.

## Checks and limitations

Run `python -m unittest discover -s tests -v` with the virtual environment's Python interpreter. **tests/test_quorum.py** covers eligibility, competing registrations, simultaneous ballots, permissions, room isolation, results, exports and persistence. For an optional desktop and mobile-width workflow, install Playwright in the same environment with `python -m pip install playwright`, then run `python -m playwright install chromium` and `python browser_check.py`. This check creates an isolated temporary database. QUORUM_CHROMIUM can point to a local Chromium executable.

The default server listens on the local computer only. Invitation links are local. This build uses a development server without public hosting, account recovery or production rate limiting. Use fictional data during evaluation. Participants see who has voted, and results are shown as totals after closure. Stored ballots remain linked to delegation records, so this system cannot guarantee secrecy. Keep the entire instance directory private, including its SQLite database and session key. It is excluded from version control. The room code alone cannot authenticate an existing member.
