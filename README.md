<p align="center"><img src="docs/clockin-banner.svg" alt="CLOCKIN — Time & Attendance" width="100%"></p>

# CLOCKIN — CTEC Time & Attendance

**CLOCKIN** is a QR-badge time-and-attendance application for simulated workplace learning.


A simulated-workplace QR-badge time clock for CTE classrooms.
Built by **Ciri** for an AI-powered classroom operations ecosystem.

Students scan a printed QR badge to clock in and out of class as if reporting to a workplace. Teachers see a live dashboard of who's "on shift" each period and can export attendance to CSV for entry into the school's official system.

![The CTEC kiosk — students scan here to clock in](docs/screenshot-kiosk.png)

---

## Deployment branding

CLOCKIN is the software product name; each school can show its own organization identity inside the application. An administrator can open **Branding** from the application navigation after signing in. The settings are stored in that installation's existing SQLite database and are not shared between deployments.

- **Product:** show CLOCKIN's own logo and name.
- **Organization:** show a configured organization/company name and logo (fallback: existing Dragon Technologies classroom logo).
- **Combined:** organization branding plus a small "Powered by CLOCKIN" label.

Administrators can configure the organization name, school name, and upload a PNG/JPEG logo up to 1 MB and 2048 x 2048 pixels. The branding form requires an administrator login and a CSRF token. Existing installations with teacher/admin accounts retain the Dragon Technologies + CTEC branding on their first upgrade; fresh installations start in Product mode. Uploaded logos are stored in the existing persistent database volume. CLOCKIN additionally applies the selected logo to printable employee badges.

This does **not** change the fictional workplace model, student employee IDs, data exchange, or deployment configuration. To customize the classroom company name, use **Branding** rather than replacing product logo assets.

---

## Table of contents

- [Deployment branding](#deployment-branding)
- [What it does](#what-it-does)
- [Install via Portainer (for teachers — easiest path)](#install-via-portainer-for-teachers--easiest-path)
- [Install via Portainer — Web editor (pre-built image)](#install-via-portainer--web-editor-pre-built-image)
- [Install manually (without Portainer)](#install-manually-without-portainer)
- [What's in the box](#whats-in-the-box)
- [Quick start (developer / source install)](#quick-start-developer--source-install)
- [How the multi-teacher model works](#how-the-multi-teacher-model-works)
- [First-run flow](#first-run-flow)
- [Daily workflow](#daily-workflow)
- [Hardware options for the kiosk](#hardware-options-for-the-kiosk)
- [Roster CSV format](#roster-csv-format)
- [Exporting the roster (and printing PVC ID cards)](#exporting-the-roster-and-printing-pvc-id-cards)
- [Editing a student](#editing-a-student)
- [Deleting a student](#deleting-a-student)
- [Password resets](#password-resets)
- [Security notes](#security-notes)
- [Backup](#backup)
- [Docker reference commands](#docker-reference-commands)
- [What's intentionally NOT in this version](#whats-intentionally-not-in-this-version)
- [What's next](#whats-next)

---

## What it does

- Students scan a QR badge (or type their Employee ID) on a classroom computer to clock in. A second scan later in the period clocks them out.
- Each teacher signs in with a username and password to see their own roster, today's clock-ins/clock-outs, and shift durations.
- Periods are **A.M.** or **P.M.** (block schedule). Filter the dashboard by either.
- Generate a printable PDF of QR badges, 8 per US-letter page, sized for standard lanyard sleeves.
- Edit a student's role, period, or course any time. Role changes are logged to a per-student timeline with the date, who changed it, and an optional note ("Promoted for excellent help desk performance").
- Permanently delete a student with a type-to-confirm safety check, when they transfer out or you fix a data-entry mistake.
- Export today's attendance to CSV for entry into your school's official attendance system.

It does **not** replace your school's attendance system. It gives students ownership of their own clock-in routine and gives you a quick reference.

**The workplace simulation:** students at **CTEC** (the school) report to work at **Dragon Technologies** — a fictional company they "work for" during class. The kiosk and badges carry the Dragon Technologies logo, so badging in feels like reporting to a real employer. If you adopt this for your own classroom, the school name, company name, and logo are easy to swap — the names are plain text and the logo is one image file in `static/img/`.

---

## Install via Portainer (for teachers — easiest path)

If you have a school server, NAS, or home server with **Docker** and **Portainer** already running, you can have this app live in about 5 minutes. You don't need to write any code or install anything beyond Portainer.

If you don't have Portainer yet, your school's IT department or a tech-savvy colleague can set it up — it's a free web interface for managing Docker containers. Skip to "Install manually (without Portainer)" below if you'd rather use the command line.

### Before you deploy — create the shared network (once per server)

CLOCKIN and Inventra talk to each other over a Docker network called
`ctec-net`. The compose files expect it to exist already, so the stack will not
start without it, even if you only run one of the two apps.

- **Portainer:** open **Networks**, click **Add network**, name it `ctec-net`,
  and click **Create the network**.
- **Command line:** `docker network create ctec-net`

If you already made it for the other app, skip this.

### Step 1 — Open Portainer in your browser

Usually at `http://your-server-ip:9443` or `http://your-server-ip:9000`. Sign in.

### Step 2 — Create a new stack

Click **Stacks** in the left sidebar → click **+ Add stack**.

- **Name:** `clockin` (lowercase, no spaces — Portainer is strict about this)

### Step 3 — Pick the Repository build method

Under **Build method**, click **Repository**.

Fill in:

- **Authentication:** leave OFF (the repo is public)
- **Repository URL:** `https://github.com/Chavi7/clockin`
- **Repository reference:** `refs/heads/main`
- **Compose path:** `compose.yml`

Leave "Automatic updates" off for now.

### Step 4 — Add the secret

Scroll down to **Environment variables** → click **+ Add an environment variable**.

- **name:** `CLOCKIN_SECRET`
- **value:** any long random string

To generate one, run this on the server:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Copy the 64-character output and paste it as the value.

### Step 5 — Deploy

Scroll to the bottom and click **Deploy the stack**.

Portainer will clone the repo, build the Docker image (2-5 minutes the first time), and start the container.

### Step 6 — Open the kiosk

Once deployment finishes, open:
```
http://your-server-ip:5000/
```

You should see the **SCAN YOUR BADGE** kiosk page.

Then go to `http://your-server-ip:5000/login` — you'll be redirected to `/setup` because the database is fresh. Create your admin account and you're live.

### Updating later

When changes are made to the code on GitHub, come back to Portainer:

**Stacks → clockin → Pull and redeploy → confirm**

That's it. The container rebuilds with the latest code, and your database survives because it's stored in a Docker volume.

---

## Install via Portainer — Web editor (pre-built image)

This is an alternative to the Repository method above. Instead of Portainer building the app from source, it downloads a ready-made image from GitHub Container Registry (GHCR). This is the simplest path if you just want to run CLOCKIN and never touch the code — no Git, no build, no GitHub account needed.

The project includes a file called `compose.web-editor.yml` for exactly this.

First create the shared `ctec-net` network, [as described above](#before-you-deploy--create-the-shared-network-once-per-server).

### Step 1 — Open Portainer

**Stacks → + Add stack.** Name it `clockin`.

### Step 2 — Choose Web editor

Under **Build method**, click **Web editor**.

### Step 3 — Paste the compose file

Paste the contents of `compose.web-editor.yml` (in this repo) into the editor. It's short — it tells Portainer to pull `ghcr.io/chavi7/clockin:latest` and run it.

### Step 4 — Add the secret

Under **Environment variables**, add one:

- **name:** `CLOCKIN_SECRET`
- **value:** a long random string

Generate one on any machine with Python:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Or, on a minimal system without Python:
```bash
head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'; echo
```

### Step 5 — Deploy

Click **Deploy the stack**. Portainer downloads the image and starts the container — faster than the Repository method since nothing is built locally.

### Updating later (web editor method)

The web-editor method runs a pre-built image. Updates are automatic — every
push to `main` builds and publishes a new image to GHCR. In Portainer, just:

**Stacks → clockin → Pull and redeploy.**

Because the compose file sets `pull_policy: always`, Portainer fetches the
newest image and restarts the container. The database in the `clockin-data`
volume is untouched.

### Publishing a new image (automatic)

The image is built and pushed to GHCR automatically by a GitHub Actions workflow
on every push to `main` and on every tagged release (see `.github/workflows/publish.yml`).
No manual steps are needed — just push to `main` and the new `:latest` image is
available within minutes.

---

## Install manually (without Portainer)

If you'd rather use the command line and you have Docker installed:

```bash
git clone https://github.com/Chavi7/clockin.git
cd clockin
echo "CLOCKIN_SECRET=$(python3 -c 'import secrets; print(secrets.token_hex(32))')" > .env
docker network create ctec-net   # once per server; skip if it already exists
docker compose up -d --build
```

Then open `http://localhost:5000/`.

To stop: `docker compose down`. To update later: `git pull && docker compose up -d --build`.

---

## What's in the box

```
clockin/
├── app.py                          # Flask app — all routes and logic
├── requirements.txt                # Python deps: Flask, qrcode, reportlab, bcrypt, gunicorn
├── sample_roster.csv               # 23 example students across 4 courses
├── README.md                       # this file
├── LICENSE                         # MIT
├── Dockerfile                      # builds the production container image
├── compose.yml                     # Docker Compose — builds from source
├── compose.web-editor.yml          # Docker Compose — pulls pre-built image from GHCR
├── .dockerignore                   # files Docker excludes from the image
├── .env.example                    # template for environment variables
├── .gitignore
├── scripts/
│   └── schema.sql                  # teachers + employees + shifts + role_history
├── templates/
│   ├── base.html
│   ├── _nav.html                   # shared nav bar partial
│   ├── kiosk.html                  # public time clock (no login)
│   ├── setup.html                  # first-run admin account creation
│   ├── login.html
│   ├── profile.html                # change own password, email, courses
│   ├── dashboard.html              # today's clock-ins + period filter
│   ├── roster.html                 # student list + CSV upload + edit/history/delete
│   ├── employee_edit.html          # edit role / period / course
│   ├── employee_history.html       # role-change timeline
│   ├── employee_delete.html        # confirm-to-delete page
│   ├── gear.html                   # what students have checked out in Inventra
│   ├── badges.html                 # print badge PDFs
│   ├── teachers.html               # admin: list of teacher accounts
│   ├── teacher_form.html           # admin: add new teacher
│   └── error.html
├── static/
│   ├── css/styles.css
│   ├── img/                        # Dragon Technologies logo (kiosk, badges, login)
│   └── js/
│       ├── jsQR.js                 # QR-decoding library (self-hosted, no CDN)
│       └── kiosk.js                # scanner + camera + manual input controller
├── docs/                           # screenshots + ID_CARD_WORKFLOW.md
└── data/                           # SQLite database lives here (auto-created)
```

---

## Quick start (developer / source install)

This path is for poking at the code or making changes. If you just want to install and use the app, see **Install via Portainer** above.

### Requirements
- Python 3.10 or newer
- Linux / macOS / Windows

### Install

```bash
git clone https://github.com/Chavi7/clockin.git
cd clockin
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configure

Set a long random secret for session signing:

```bash
export CLOCKIN_SECRET="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```

On Linux, put this in `~/.bashrc` or in your systemd unit's `Environment=` lines. On Windows PowerShell:

```powershell
$env:CLOCKIN_SECRET = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 64 | ForEach-Object {[char]$_})
```

A `.env.example` is included as a template — copy it to `.env` and fill it in if you'd rather use a file.

### Run

```bash
python app.py
```

Output:
```
 * Running on http://0.0.0.0:5000
```

From any classroom computer on the same network, open `http://your-server-ip:5000/`. The kiosk page is public — no login needed.

---

## How the multi-teacher model works

**Login identifier: username, not email.** Each teacher picks a username (3-32 characters; letters, digits, dots, underscores, hyphens). Usernames are case-insensitive — `Chavis` and `chavis` are the same account. Email is optional and used only for future password reset features.

**Roles:**
- **Admin** — full access. Sees every teacher's roster and today's activity. Creates teacher accounts. Promotes/demotes other teachers. Resets passwords. Reassigns student ownership. Can delete any student.
- **Teacher** — sees only their own roster. Uploads their own CSV. Prints their own badges. Edits, deactivates, or deletes their own students.

**Student ownership:**
- Every student belongs to exactly one teacher (the one who uploaded them).
- If a second teacher uploads a CSV containing a student already owned by someone else, that row is **skipped** with a warning. No silent overwrites.
- Admins can reassign ownership manually from the Roster page in "ALL TEACHERS" view.

**The kiosk is shared:**
- One public time clock URL for the whole school. Any student from any teacher's roster can clock in from it.
- The dashboard each teacher sees is filtered to their own students. Admins can toggle "MY STUDENTS / ALL TEACHERS".

**Account creation:**
- Admin-only. No self-signup. You (the first admin) create accounts for other teachers and hand them an initial password in person.
- Teachers are required to change the initial password on first login.

---

## First-run flow

1. From any computer, open `http://your-server-ip:5000/login`.
2. The system detects there are no accounts and redirects you to **/setup**.
3. Enter your full name, a username, an optional email, your courses (also optional), and a password (at least 8 characters). This becomes the first admin account.
4. Log in with your username and password.
5. Click **ROSTER** and upload your CSV. Use the **BLANK TEMPLATE** or **EXAMPLE TEMPLATE** button to download a starter file. (The **EXPORT ROSTER** button on the same page downloads your roster back out — useful later for printing PVC ID cards.)
6. Click **BADGES** to print a PDF of QR badges for the students you just uploaded.
7. To add another teacher: **TEACHERS → + ADD TEACHER**. Give them their username and initial password in person. They'll be forced to change it on first login.

![The teacher login screen](docs/screenshot-login.png)

---

## Daily workflow

### For students (the kiosk)
- The kiosk is always public at `http://your-server-ip:5000/`. No login.
- Scan badge → green **CLOCKED IN** screen with name, role, and period.
- Scan again at end of period → blue **CLOCKED OUT** screen with shift duration.

### For teachers
- Sign in at `/login`.
- The **TODAY** page shows your students who clocked in, who clocked out, and who isn't here yet, organized by period.
- Filter by **A.M.** or **P.M.** with the period chips.
- Click **EXPORT CSV** to get a file for entering into your school's official attendance system.

![The teacher dashboard — today's clock-ins by period](docs/screenshot-dashboard.png)

### For admins
- All of the above, plus:
- On the dashboard and roster, toggle **VIEW: MY STUDENTS / ALL TEACHERS** to see other teachers' data.
- Manage teacher accounts from the **TEACHERS** page (create, promote, reset password, deactivate).

The roster page lists every student with buttons to edit, view history, deactivate, or delete:

![The roster page](docs/screenshot-roster.png)

---

## Hardware options for the kiosk

The kiosk supports three input modes:

| Mode | Cost | Pros | Cons |
|------|------|------|------|
| **USB scanner** | $15–25 | Fastest. Auto-submits. Most "workplace" feel. | Need to buy one. |
| **Webcam** | $0 (built-in) | Works on any classroom PC. | Slower; lighting matters; requires HTTPS for non-localhost. |
| **Type ID** | $0 | Fallback when nothing else works. | Easy to fake; only as a backup. |

Default is USB scanner. The kiosk auto-resets 5 seconds after each scan.

**Note on webcam mode:** browsers only allow camera access on `http://localhost` or HTTPS. If you'll be accessing the kiosk from other classroom computers over the LAN, the USB scanner and Type ID modes work over plain HTTP, but the in-browser camera does not.

The **BADGES** page generates a print-ready PDF — 8 badges per US-letter page in a 2×4 grid. Each badge is 3.5″ × 2.25″ (standard ID-card size, fits common lanyard sleeves) and carries a QR code, the student's name, role, and Employee ID:

![Printable QR badge sheet](docs/screenshot-badges.png)

---

## Roster CSV format

**The fastest way:** go to the **ROSTER** page and click **EXAMPLE TEMPLATE**. You'll get a CSV with realistic sample rows. Edit it in Excel or Google Sheets, save as CSV, upload.

If you want to start from scratch, click **BLANK TEMPLATE** instead — just the headers.

### Columns

| Column | Required? | What it is |
|---|---|---|
| `name` | Required | The student's full name in one column (e.g. `Alex Rivera`). The app splits it on import — first word becomes the first name, the rest becomes the last name, so multi-word surnames like `Maria De La Cruz` stay intact. |
| `student_id` | Recommended | Your school's official student ID number. Used as the "SCHOOL ID #" on printed PVC cards. Encoded in the badge QR. |
| `school_year` | Optional | Academic year like `2026-2027`. Used on PVC ID cards. CLOCKIN itself doesn't display it; it's stored so the roster export can feed the card-printing workflow. |
| `school` | Required | The real school name. Appears on the paper badge header. (The Dragon Technologies company branding is built into the app — this field is the actual school.) |
| `role` | Optional | Workplace role (Help Desk Manager, Desktop Technician, SOC Analyst, etc.). Appears on the paper badge. |
| `course` | Recommended | Which class. Used for the auto-generated Employee ID prefix. |
| `period` | Optional | Must be `A.M.` or `P.M.`. Variants like `am`, `morning`, `afternoon`, `1`, `2` get normalized automatically. |
| `employee_id` | Optional | Leave out entirely or leave blank to auto-generate. Fill in only if you want a specific ID (e.g. matching a school-issued number). |

**Backward compatibility:** older CSVs that use separate `first_name` and `last_name` columns still upload correctly. If both `name` and `first_name`/`last_name` are present, `name` wins.

### Auto-generated Employee IDs

Leave the `employee_id` column blank and the system fills it in based on the course:

| Course | Generated prefix |
|---|---|
| IT Fundamentals | `ITF-001`, `ITF-002`, `ITF-003`... |
| Cybersecurity 1 | `CYB1-001`, `CYB1-002`... |
| Cybersecurity 2 | `CYB2-001`, `CYB2-002`... |
| Computer Engineering 1 | `CE1-001`, `CE1-002`... |
| Computer Engineering 2 | `CE2-001`, `CE2-002`... |
| (anything else / blank) | `STU-001`, `STU-002`... |

Numbering continues from the highest existing ID, so re-uploading new students later won't collide.

If you want a specific ID (e.g. matching a school-issued number), just type it in the `employee_id` column and it'll be used as-is.

### Re-uploading a roster

Uploading the same list again does not add a second copy of each student. When `employee_id` is blank, CLOCKIN looks for one of **your own** students with the same `student_id` and updates that student, keeping their Employee ID — so badges you already printed still scan correctly. The usual case is fixing a typo in the CSV and uploading it again: same class, corrected.

A filled-in `employee_id` always wins over `student_id`. If two or more of your students already share a `student_id`, that row is skipped and reported instead of being changed — nothing is merged or deleted quietly.

### Teacher courses

When you create the first admin account (and when admins create new teachers), there's an optional **COURSES YOU TEACH** field. Type the courses informally — `Cyber 1, CompE 2, IT Fund` — and the system normalizes them behind the scenes to canonical names (`Cybersecurity 1, Computer Engineering 2, IT Fundamentals`).

You can update your own courses any time from the **PROFILE** page.

Recognized variants for each course:
- **IT Fundamentals** — `IT Fund`, `ITF`, `Fundamentals`
- **Cybersecurity 1** — `Cyber 1`, `Cyber I`, `CYB1`, `Cybersecurity I`
- **Cybersecurity 2** — `Cyber 2`, `Cyber II`, `CYB2`
- **Computer Engineering 1** — `Comp Eng 1`, `CompE 1`, `CE1`
- **Computer Engineering 2** — `Comp Eng 2`, `CompE 2`, `CE2`

Anything else gets stored as you typed it.

---

## Exporting the roster (and printing PVC ID cards)

The Roster page has an **EXPORT ROSTER** button that downloads a CSV of your full student list, including the auto-generated Employee IDs, the `student_id`, and the `school_year`. This is different from the dashboard's attendance export — that one is just today's clock-ins. This one is the master student list.

Why it matters: the export is what feeds the **physical PVC ID card** workflow. CLOCKIN is the master roster (it owns the Employee IDs); the export gives you a CSV that can be enriched in a spreadsheet and fed into card-printing software for batch printing on a MagiCard 600 (or similar).

The complete card workflow, including the spreadsheet formula that builds a QR-data column for the card printer, is in `docs/ID_CARD_WORKFLOW.md`. Short version:

1. Click **EXPORT ROSTER** on the Roster page
2. Open the CSV in Excel or Numbers; add a `photo` column (filename per student) and a `qr_data` column (one formula assembles the QR JSON from the other columns)
3. In the card software, point its database/batch feature at the CSV and map columns to the front and back fields
4. Batch print — every card gets its photo, QR, and text fields automatically

The QR data in that workflow is the **same JSON** the paper badge QR uses, so a PVC card printed this way and a paper badge from the BADGES page both scan identically at the kiosk.

---

## Editing a student

On the Roster page, click **EDIT** next to any student to open the edit form. You can change:

- **Role** — free text with autocomplete suggestions for common workplace roles
- **Period** — A.M. / P.M. / Unassigned
- **Course** — pick from your 5 courses or keep an existing custom value
- **Note** — optional reason for the change (only saved when the role changes)

![The employee edit form](docs/screenshot-edit.png)

**Role changes are logged to a per-student history**, viewable by clicking **HISTORY** next to the row. Period and course changes are applied silently — they're routine administrative details that don't deserve a history record.

The history page shows a timeline of every role change with the date, the teacher who made it, and the note. Useful for tracking "promotions" in the workplace simulation.

![The role-change history timeline](docs/screenshot-history.png)

---

## Deleting a student

Two ways to remove a student from your roster:

**Deactivate** (the safe option) hides them from all views but keeps the database row, shift records, and role history. Use this for students who transfer out, students who shouldn't appear right now, or anyone you might need attendance records for later.

**Permanently Delete** (the irreversible option) wipes the employee row, every shift they ever logged, and their entire role history. Use this for data-entry mistakes or rare cleanup. The confirmation page shows exactly what'll be deleted and requires you to type the student's Employee ID exactly to confirm.

Owners (the teacher who uploaded the student) and admins can delete. Other teachers cannot touch students that aren't theirs.

---

## Password resets

There's no email server yet. When a teacher forgets their password:

1. As admin, go to **TEACHERS**.
2. Click **RESET PASSWORD** next to their name.
3. A temporary password is shown in a flash message at the top of the screen.
4. **Copy it and give it to them in person** — it won't be shown again.
5. They log in with that temporary password and are forced to change it immediately.

Later, when we add email infrastructure, this will become a self-service "forgot password" link.

---

## Linking with Inventra

Set the same `CLOCKIN_API_KEY` (a long random string) on both apps. Then:

- **Roster, CLOCKIN → Inventra.** In Inventra, an admin clicks **Roster → Sync from CLOCKIN**.
- **Gear, Inventra → CLOCKIN.** The **GEAR** page here shows what students have checked out and what is overdue. Teachers see their own students. Admins can switch to all teachers. It is read live from Inventra and nothing is stored in CLOCKIN.

If Inventra is off or the keys don't match, the GEAR page says so and the rest of CLOCKIN is unaffected. `INVENTRA_URL` defaults to `http://inventory-manager:5000` in the compose files. Set it to an empty value to hide the page.

---

## Security notes

What's secure:
- Passwords stored as bcrypt hashes (not plaintext, not reversible)
- Session cookies signed with `CLOCKIN_SECRET` — can't be forged without the secret
- Role-based access enforced on every protected route (not just hidden in the UI)
- Type-to-confirm safety check on permanent delete
- One-admin-minimum guard prevents accidentally locking out all admins

What's intentionally simple:
- No HTTPS by default. Fine for a firewalled classroom LAN. Add a reverse proxy (Caddy, nginx) with Let's Encrypt if you ever expose this to the public internet.
- No CSRF tokens on POST forms. Acceptable for a single-LAN tool; add Flask-WTF if you expose beyond your school's network.
- No rate limiting on login. Use strong passwords.
- Sessions live 12 hours. Adjust `PERMANENT_SESSION_LIFETIME` in `app.py` to change.

---

## Backup

The database is a single SQLite file. **Which backup method you use depends on how you're running the app:**

- **Running from source** (the `python app.py` path) → use the file-copy method below.
- **Running in Docker** (Portainer or `docker compose`) → use the Docker-volume method below, because the database lives inside a named volume, not in the project folder.

### If running from source

The database is `data/clockin.db`. To back up:

```bash
cp data/clockin.db data/clockin-backup-$(date +%Y%m%d).db
```

Set up a daily cron job to do this automatically. The file is small (under 1 MB even with a year of data) so it's cheap to keep many copies.

On Windows PowerShell:
```powershell
Copy-Item data\clockin.db "data\clockin-backup-$(Get-Date -Format yyyyMMdd).db"
```

### If running in Docker

The database is in a named volume (`clockin-data`). Back it up like this:

```bash
docker run --rm -v clockin-data:/data -v "$PWD":/backup alpine \
  tar czf /backup/clockin-backup-$(date +%Y%m%d).tar.gz -C /data .
```

To restore:

```bash
docker run --rm -v clockin-data:/data -v "$PWD":/backup alpine \
  tar xzf /backup/clockin-backup-YYYYMMDD.tar.gz -C /data
```

---

## Docker reference commands

The project ships with a `Dockerfile`, `compose.yml`, and `.dockerignore`. The Portainer install above is the easiest way for most people, but if you're running Docker directly from a terminal, these are the commands worth knowing:

```bash
# Build and start
docker compose up -d --build

# Watch the logs
docker compose logs -f

# Stop (data preserved in the named volume)
docker compose down

# Stop AND wipe the database (irreversible)
docker compose down -v

# Pull latest code and rebuild
git pull && docker compose up -d --build
```

The container runs Gunicorn (production WSGI server) with 2 workers, exposes port 5000, restarts automatically on failure, and reports health to Docker every 30 seconds. The SQLite database lives in a Docker named volume called `clockin-data`, so rebuilding the image doesn't lose data.

To change the host port (e.g. run on 8080 instead of 5000), edit `.env`:

```
CLOCKIN_PORT=8080
```

Clock-ins are stored in UTC and shown in the classroom's timezone, which defaults to `America/New_York`. "Today" on the dashboard means today in that zone, so the sheet does not roll over at 7 or 8 pm local time.

Then `docker compose up -d` to apply.

To use another timezone, set it in `.env` and restart the same way:

```
CLOCKIN_TZ=America/Chicago
```

Any IANA timezone name works; daylight saving is handled automatically.

---

## What's intentionally NOT in this version

- No HTTPS by default. The app runs over plain HTTP, which is fine for a firewalled classroom LAN. See **Security notes** for how to add HTTPS with a reverse proxy.
- No tickets, no inventory, no AI agents. Those are upcoming modules.
- No buddy-punching prevention. If students scan each other's badges, the log will show it — but the system trusts the scan.
- No mobile app. The web kiosk works on any browser, including phones.
- No email notifications. Email is collected only for future password reset.

These are deliberate cuts to keep the MVP small enough to validate in real classroom use before layering on more.

---

## What's next

This is **Module 1** of a larger system. Upcoming modules will be **independent containers** that share the CLOCKIN-issued `employee_id` as their integration key — students scan the same physical badge across every module:

- **Inventra** — asset tracking, check-out/check-in of classroom hardware
- **Ticket Management Agent** — students submit and resolve troubleshooting tickets like real help desk technicians
- **Lab Dispatch Agent** — assign individualized labs and work orders
- **AI Tutor Agent** — Socratic guidance for certification prep
- **Incident Response Agent** — generate cybersecurity scenarios for SOC simulation

Each module owns its own database. They sync students via CSV export from CLOCKIN (the master roster), keyed on `employee_id`. The **Inventory Manager** can also pull the roster directly from CLOCKIN's `/api/roster` endpoint (protected by a shared `CLOCKIN_API_KEY`), avoiding the CSV step entirely. In the other direction, CLOCKIN's **GEAR** page reads what is checked out from Inventra (see [Linking with Inventra](#linking-with-inventra)). Both apps join a shared Docker network (`ctec-net`) so they can reach each other by container name. This keeps modules independently deployable while removing the manual sync friction.

— Ciri
