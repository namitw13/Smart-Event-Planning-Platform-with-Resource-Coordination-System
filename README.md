# Eventory

### Smart Event Planning Platform with Resource Coordination System

Eventory is a Django-based event management platform developed as part of the **Infosys Springboard Virtual Internship**. It centralizes event planning, registration, ticketing, attendance, finance, and event-related communication into one platform.

## Features

- **Role-Based Access:** Separate dashboards and permissions for Admin, Organizer, and User.
- **Event Management:** Create, edit, submit, approve, and manage events.
- **Registration & Approvals:** Event registration, approval workflows, and duplicate registration prevention.
- **Digital Tickets:** Generate tickets with unique IDs, tokens, QR codes, and PDF downloads.
- **QR Attendance:** Verify tickets using manual tokens, QR uploads, or camera scanning.
- **Notifications & Reminders:** In-app notifications and scheduled event reminders.
- **Finance Management:** Budgets, expenses, sponsorships, approvals, financial summaries, and CSV exports.
- **AI Assistant:** Gemini-powered chatbot for answering questions using permitted platform data.
- **Analytics Dashboard:** Event, registration, attendance, and finance insights based on user permissions.
- **Community & Personalization:** Profiles, connection requests, collaboration features, and customizable dashboards.

## Tech Stack

**Backend:** Python, Django  
**Frontend:** HTML, CSS, JavaScript, Bootstrap  
**Database:** SQLite / configured project database  
**AI:** Google Gemini API  
**Libraries:** ReportLab, Pillow, QR generation and scanning libraries

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/namitw13/Smart-Event-Planning-Platform-with-Resource-Coordination-System.git
cd Smart-Event-Planning-Platform-with-Resource-Coordination-System
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows:**
```bash
venv\Scripts\activate
```

**macOS / Linux:**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root and add the required configuration:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Keep your API keys private. Do not commit the `.env` file to GitHub.

### 5. Apply database migrations

```bash
python manage.py migrate
```

### 6. Create an admin account

```bash
python manage.py createsuperuser
```

Follow the prompts to set up the account.

### 7. Start the development server

```bash
python manage.py runserver
```

Open the application at:

http://127.0.0.1:8000/

## Event Reminder Command

To send scheduled event reminders:

```bash
python manage.py send_event_reminders
```

## Project Structure

```text
├── manage.py
├── requirements.txt
├── templates/
├── static/
├── models.py
├── views.py
├── finance_views.py
├── ticket_views.py
├── analytics_views.py
├── chatbot_ai.py
└── chatbot_context.py
```

## Team

Developed as part of the **Infosys Springboard Virtual Internship**.



## License

This project is developed for educational and demonstration purposes.
