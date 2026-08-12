# 🎟️ Event Management Platform

A full-stack **Django-based Event Management Platform** designed to
manage the complete event lifecycle --- from event creation and approval
to attendee registration, digital tickets, QR-based verification,
attendance tracking, notifications, and event finances.

The platform supports three primary roles:

-   👑 **Admin** --- Platform-wide management and approvals
-   🎯 **Organizer** --- Create and manage their own events
-   👤 **User** --- Discover events, register, wishlist, and manage
    tickets

------------------------------------------------------------------------

## ✨ Key Features

### 🔐 Role-Based Authentication

-   Admin, Organizer, and User roles
-   User/Organizer signup
-   Secure login with validation and error messages
-   Backend-enforced role permissions
-   Organizers can only manage their own events

### 📅 Event Management

-   Create, edit, and manage events
-   Event categories and descriptions
-   Event scheduling and capacity management
-   Unique Event UID validation
-   Duplicate event prevention
-   Event approval workflow
-   Event lifecycle management:
    -   Pending Approval
    -   Approved / Upcoming
    -   Ongoing
    -   Completed
    -   Rejected
    -   Cancelled
-   Automatic event status transitions
-   Completed-event registration and modification restrictions

### 📝 Registration & Wishlist

-   Browse available events
-   Event registration and cancellation
-   Registration approval/rejection
-   Duplicate registration prevention
-   User registration history
-   Add/remove events from wishlist
-   Dedicated wishlist page

### 🎫 Digital Tickets & QR Verification

-   Automatic digital ticket generation
-   Unique ticket IDs
-   QR code generation
-   Downloadable ticket PDF
-   Standalone QR code download
-   Manual QR token verification
-   QR image verification
-   Duplicate check-in prevention

### 📍 Attendance Tracking

-   QR-based attendance verification
-   Mark attendee as present
-   Check-in timestamp
-   Attendance status
-   Attendance statistics
-   Registered vs checked-in reporting

### 🔔 Notifications

-   Registration notifications
-   Wishlist notifications
-   Event approval/rejection notifications
-   Event cancellation/completion notifications
-   Community notifications
-   Upcoming event reminders
-   Event-start reminders
-   Duplicate scheduled notification prevention

### 🤝 Community & Connections

-   Collaborator invitations
-   Volunteer requests
-   Accept/reject interactions
-   Community-related notifications

### 🎨 Dashboard Customization

-   Light / Dark / System themes
-   Accent color customization
-   Dashboard widget visibility
-   Sidebar customization
-   Sidebar collapse/expand
-   Layout and density options
-   Persistent user preferences
-   Reset dashboard configuration

### 💰 Event Finance Management

-   Event budgets
-   Expense management
-   Expense categories
-   Expense approval workflow
-   Sponsorship management
-   Sponsorship revenue tracking
-   Budget utilization
-   Remaining budget calculation
-   Financial summaries
-   Expense, sponsorship, and financial CSV exports

------------------------------------------------------------------------

## 🏗️ Project Structure

The project follows a Django application structure.

``` text
django-event-management/
│
├── manage.py
├── requirements.txt
│
├── <Django applications>/
│   ├── models.py
│   ├── views.py
│   ├── urls.py
│   ├── forms.py
│   └── ...
│
├── templates/
├── static/
├── media/
└── ...
```

The exact app/folder names may vary depending on the current project
structure.

------------------------------------------------------------------------

# 🚀 Getting Started

## Prerequisites

Make sure you have installed:

-   Python 3.10+ recommended
-   pip
-   Git

Check your Python installation:

``` bash
python --version
```

Check pip:

``` bash
pip --version
```

------------------------------------------------------------------------

## 1. Clone the Repository

``` bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPOSITORY.git
```

Move into the project:

``` bash
cd YOUR_REPOSITORY
```

------------------------------------------------------------------------

## 2. Create a Virtual Environment

### Windows

``` bash
python -m venv venv
```

Activate it:

``` bash
venv\Scripts\activate
```

### macOS / Linux

``` bash
python3 -m venv venv
```

Activate it:

``` bash
source venv/bin/activate
```

Once activated, your terminal should show something similar to:

``` text
(venv)
```

------------------------------------------------------------------------

## 3. Install Dependencies

``` bash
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
