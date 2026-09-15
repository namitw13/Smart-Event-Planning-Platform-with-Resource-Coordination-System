# Django Event Management System.

## How To Setup On Linux
1. Clone This Project `git clone https://github.com/sajib1066/django-event-management.git`
2. Go to Project Directory `cd django-event-management`
3. Create a Virtual Environment `python3 -m venv env`
4. Activate Virtual Environment `source env/bin/activate`
5. Install Requirements Package `pip install -r requirements.txt`
6. Migrate Database `python manage.py migrate`
7. Create Super User `python manage.py createsuperuser`
8. Finally Run The Project `python manage.py runserver`

## Preview
![event-management](https://user-images.githubusercontent.com/39632170/88448650-d641af80-ce61-11ea-85e1-dc256d1e8155.png)

## Phase 4: Gemini chatbot, camera QR scan, analytics dashboard

### Gemini API key setup (optional but recommended)
The Platform Guide chatbot understands natural-language questions when a
Gemini API key is configured. Without one, it still works using its
original local FAQ matcher — nothing breaks.

1. Go to **Google AI Studio**: https://aistudio.google.com/apikey
2. Sign in with a Google account and click **Create API key**.
3. Copy the key.
4. In the project root (same folder as `manage.py`), copy `.env.example` to `.env`:
   ```
   cp .env.example .env
   ```
5. Open `.env` and set:
   ```
   GEMINI_API_KEY=your_actual_key_here
   ```
6. `.env` is already listed in `.gitignore` — it will not be committed.

### New dependency install
```
pip install -r requirements.txt
```

If the project does not contain a `requirements.txt`, install the
dependencies specified by the project before continuing.

------------------------------------------------------------------------

## 4. Configure Environment Variables

If the project uses environment variables, create a `.env` file in the
project root.

Example:

``` env
SECRET_KEY=your-secret-key
DEBUG=True
```

Do **not** commit `.env` files or secret credentials to GitHub.

If the current project does not require additional environment variables
for local development, this step can be skipped.

------------------------------------------------------------------------

## 5. Apply Database Migrations

First check the migration status:

``` bash
python manage.py showmigrations
```

Then apply existing migrations:

``` bash
python manage.py migrate
```

If Django reports model changes that do not have migrations, run:

``` bash
python manage.py makemigrations
```

and then:

``` bash
python manage.py migrate
```

> **Recommended:** use the migration files included with the project and
> run `migrate` first.

------------------------------------------------------------------------

## 6. Create an Admin Account

If you need a Django superuser for development:

``` bash
python manage.py createsuperuser
```

Follow the prompts.

The application also provides its own Admin functionality, so the Django
Admin interface should generally be used only for
development/administrative purposes where necessary.

------------------------------------------------------------------------

## 7. Start the Development Server

``` bash
python manage.py runserver
```

You should see something similar to:

``` text
Starting development server at http://127.0.0.1:8000/
```

Open:

**http://127.0.0.1:8000/**

------------------------------------------------------------------------

# 🧪 Development Workflow

After making model changes:

``` bash
python manage.py makemigrations
python manage.py migrate
```

Run the development server:

``` bash
python manage.py runserver
```

To stop the server:

``` text
CTRL + C
```

------------------------------------------------------------------------

# 🔔 Scheduled Event Reminders

The application includes a Django-side scheduled reminder mechanism.

Run the reminder command manually during local development:

``` bash
python manage.py send_event_reminders
```

This checks eligible events and registrations and creates the
appropriate notifications while preventing duplicate reminders.

For production deployment, this command can later be connected to an
external scheduler. Production hosting/scheduling configuration is
intentionally outside the scope of this repository.

------------------------------------------------------------------------

# 📊 Main User Flows

## Admin

``` text
Login
  ↓
Admin Dashboard
  ↓
Review Events
  ↓
Approve / Reject Events
  ↓
Manage Users & Organizers
  ↓
Manage Registrations
  ↓
Verify Tickets / Attendance
  ↓
Manage Financials
  ↓
Reports & Analytics
```

## Organizer

``` text
Signup / Login
  ↓
Create Event
  ↓
Pending Admin Approval
  ↓
Event Approved
  ↓
Manage Own Event
  ↓
View Participants
  ↓
Verify Tickets / Attendance
  ↓
Manage Expenses & Sponsorships
```

## User

``` text
Signup / Login
  ↓
Browse Events
  ↓
View Event
  ↓
Wishlist / Register
  ↓
Registration Approval
  ↓
Digital Ticket
  ↓
QR Verification at Event
  ↓
Attendance
```

------------------------------------------------------------------------

# 🛡️ Permission Model

  Feature                    Admin     Organizer    User
  ------------------------ ---------- ------------ ------
  Manage all events            ✅          ❌        ❌
  Create events                ✅          ✅        ❌
  Approve events               ✅          ❌        ❌
  Manage own events            ✅          ✅        ❌
  Register for events          ❌          ❌        ✅
  Wishlist                  Optional    Optional     ✅
  Approve registrations        ✅      Own events    ❌
  View participants            ✅      Own events    ❌
  QR verification              ✅      Own events    ❌
  Attendance management        ✅      Own events    ❌
  Budget management            ✅      Own events    ❌
  Expense approval             ✅          ❌        ❌
  Sponsorship management       ✅      Own events    ❌
  Platform settings            ✅          ❌        ❌

All important permissions are enforced on the backend rather than
relying only on frontend visibility.

------------------------------------------------------------------------

# 🗃️ Data & Local Development

The project is intended to be runnable locally using Django.

Local development generally uses:

``` text
Django
   ↓
Application Models
   ↓
Local Database
```

Database configuration depends on the current project settings.

Do not commit:

-   `db.sqlite3`
-   `.env`
-   passwords
-   API keys
-   private credentials

------------------------------------------------------------------------

# 📦 Useful Django Commands

Run the development server:

``` bash
python manage.py runserver
```

Check migrations:

``` bash
python manage.py showmigrations
```

Create migrations:

``` bash
python manage.py makemigrations
```

Apply migrations:

``` bash
python manage.py migrate
```

Create an admin user:

``` bash
python manage.py createsuperuser
```

Open Django shell:

``` bash
python manage.py shell
```

Run tests:

``` bash
python manage.py test
```

Run scheduled event reminders:

``` bash
python manage.py send_event_reminders
```

------------------------------------------------------------------------

# 🧹 Recommended `.gitignore`

Before pushing the project to GitHub, make sure files such as these are
ignored:

``` gitignore
__pycache__/
*.py[cod]
*.log

venv/
env/
.venv/

.env
.env.*

db.sqlite3
media/
staticfiles/

.vscode/
.idea/

*.zip
*.rar
*.7z

.DS_Store
Thumbs.db
```

------------------------------------------------------------------------

# 🗺️ Current Development Scope

The implemented platform currently focuses on:

-   Event management
-   Event lifecycle
-   Event approval
-   Registration
-   Digital tickets
-   QR verification
-   Attendance
-   Notifications
-   Community interactions
-   Dashboard customization
-   Event financial management

Additional requirements can be added in future development phases
without changing the core architecture.

------------------------------------------------------------------------

## 👨‍💻 Development Notes

This project is designed primarily as a local Django application for
development and demonstration.

Hosting, deployment, external database configuration, Docker, and CI/CD
are intentionally outside the current project scope.

------------------------------------------------------------------------

## 📄 License

Add the appropriate project license here if this project is intended for
public distribution.

------------------------------------------------------------------------

### Built with ❤️ using Django

**Event Management Platform**
