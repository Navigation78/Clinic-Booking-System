# Clinic Booking System

A REST API for a small clinic with five doctors. Patients can see which 30-minute slots are free for a doctor on a given day, book one, cancel it, or move it to another slot. Built as a take-home assessment for an Implementation Engineer role.

| | |
|---|---|
| **Live URL** | `https://clinic-booking-system-production-a1761c75.up.railway.app/`) |
| **API docs** | This README (see [API reference](#3-api-reference)) |
| **Deploy branch** | `main` (see [Deployment and CI/CD](#5-deployment-and-cicd)) |

---

## 1. System design

### 1.1 The problem, in my own words

A clinic has 5 doctors. Each has set working hours and sees patients in 30-minute slots. A patient must be able to:

1. see which slots are free for a doctor on a given date
2. book one of those slots
3. cancel a booked slot
4. reschedule it to a new slot (the old slot becomes bookable again)

Once a slot is booked, nobody else can take it. If it is cancelled, it becomes bookable again. The clinic is small now, but there is a plan to scale. The design should not block growth.

### 1.2 Technology choices and why

| Layer | Choice | Why |
|---|---|---|
| Language / framework | **Python, Django + Django REST Framework (DRF)** | Django gives me a mature ORM, migrations, an admin site for managing doctors and patients, and security defaults (SQL injection protection through the ORM, XSS and CSRF protections, password hashing). DRF adds the JSON API layer: serializers, validation and consistent error responses. |
| Database | **PostgreSQL** | The data is structured and relational (doctors, patients, appointments). Postgres supports the one feature this design leans on most: a *partial unique constraint* that stops double booking at the database level. |
| Packaging | **Docker + docker-compose** | A reviewer can run the app and database with one command, and the same image is deployed. |
| Web server | **Gunicorn** | Django's built-in server is for development only. |
| Static files | **WhiteNoise** | Serves the Django admin's CSS and JavaScript from the same container, with no separate file server. |
| CI/CD | **GitHub Actions** | Tests run on every pull request, and a merge to `main` deploys. |
| Hosting | **Railway** (app and PostgreSQL database in one project) | Gives a public URL, builds and runs my Dockerfile, and includes a PostgreSQL database on a plan that needs no payment card. See "Why Railway?" below. |



**Why not Go?** The assessment allows Go, and I know it well enough to have built this in it. I chose Django because the strengths that make Go excellent are not the ones this system needs:

- **Go's main strengths are raw throughput, lightweight concurrency and small, fast, single-binary services.** A clinic with five doctors will see a handful of requests per second at most, so those strengths would go unused.
- **The hard problem here is correctness under concurrent bookings, and the language does not solve it.** Go's goroutines and mutexes only protect a single running process. Once the app runs as more than one instance, the only reliable guard against double booking is a constraint in PostgreSQL (see 1.6), and that constraint works the same in either language.
- **Go's standard library is minimal by design.** The standard library gives me a solid HTTP server, but there is no built-in ORM, migration system, request validation, admin interface or test database management. In Go I would assemble a router, a database layer, a migration tool and a validation approach myself, and write my own admin and seeding tooling. That is more code to write and defend, and it spends time that should go on the booking rules and tests.
- **This is a data-centric, relational CRUD API with business rules**, which is the problem Django is built around.

The trade-off is that I do not show Go in this submission, and I give up Go's performance headroom. If the clinic grew into something that needed to handle heavy concurrency, such as thousands of simultaneous users or large-scale notification fan-out, a Go service for that part would be a reasonable addition (see 1.12).

**Why Django?** Django and Django REST Framework give me, out of the box, the parts that this system leans on:

- **An ORM and migrations**, so the data model is defined once in Python, and the partial unique constraint that prevents double booking is declared directly in the model.
- **Serializers and validation**, plus consistent error handling, which is exactly what the endpoint requirements ask for (meaningful errors with correct status codes).
- **The admin site**, which lets me create and manage doctors, working hours and patients without building extra endpoints. There is no patient-creation endpoint in the assessment.
- **A test runner that creates a temporary test database automatically**, which makes testing the booking rules against a real PostgreSQL database straightforward.
- **Security defaults**, including protection against SQL injection through the ORM, and password hashing.
- **A mature, well-documented ecosystem**, so the problems I run into have well-known solutions.

I am less familiar with Django than with Go, so this was not the comfortable choice. I chose it because it is the better fit for this problem, and I accept the extra learning as a cost.

**Why not AWS, GCP or Azure?** The three biggest cloud providers were not options for me in the time available:

- **AWS:** I could not complete the account verification (the phone number verification failed), so I could not create an account.
- **Azure:** my free account expired a few days ago, and I have no active subscription.
- **GCP:** creating an account fails.

Without an active account on any of them, and with a short deadline, I looked at platforms I could sign up to and deploy to immediately (see below).


**Why not Fly.io?** Fly.io was my first choice because it deploys Docker images directly and lets me choose the region. I could not use it. It has no free tier, and it requires a payment card on file to keep an app running beyond a 7-day trial. I did not have a payment card available in the time I had.

**Why Railway?** I looked at the platforms I could sign up to without a payment card: Render and Railway. I chose Railway because:

- **No card is required.** Its Free plan includes a monthly usage credit and needs no credit card.
- **The database does not expire.** Render's free PostgreSQL database expires 30 days after it is created, and a reviewer may open my link after that. On Railway the database is a normal service in the same project, which draws on the same credit and has no fixed expiry that I could find.
- **It runs my Dockerfile**, so the image I run locally is the image that runs in production.
- **One project holds both the app and the database**, which keeps the setup simple to explain.

The trade-offs are:

- On the Free plan, services sleep when idle, so the first request after a quiet period can be slow.
- The monthly credit is shared by the app and the database. If it runs out, the services stop until the next billing cycle.
- The Free plan does not let me choose a region, so the app is not placed close to Kenya.


### 1.3 Architecture: a modular monolith

One Django project and one deployable service, organised into layers so each part has one job and the booking rules can be tested without HTTP.

```
Client
  |
  v
views.py          receives the request, returns the response
  |
  v
serializers.py    checks the shape of the incoming data (types, required fields)
  |
  v
services/         the booking rules: availability, book, cancel, reschedule
  |
  v
models.py         the data, plus the database constraint that prevents double booking
  |
  v
PostgreSQL
```

### 1.4 Data model

| Model | Fields | Notes |
|---|---|---|
| **Doctor** | `id` (UUID), `name`, `specialty`  | 5 doctors are created by the seed command. |
| **Patient** | `id` (UUID), `name`, `phone`, `email` | `phone` is required and must be a Kenyan mobile number (see 1.11); `email` is optional. There is no patient-creation endpoint in the assessment, so patients are created by the seed command or the Django admin. |
| **WorkingHours** | `id`, `doctor` (FK), `weekday` (0-6), `start_time`, `end_time` | One working window per doctor per weekday, enforced by a database constraint, so there are no lunch breaks. A doctor with no row for a weekday does not work that day. |
| **Appointment** | `id` (UUID), `doctor` (FK), `patient` (FK), `start_time`, `end_time`, `status` (`booked` or `cancelled`), `cancel_reason`, `cancelled_at`, `created_at`, `updated_at` | `end_time` is always `start_time` + 30 minutes. |

**There is no Slot table.** A slot is a calculated time window, not a stored record (see 1.5). Only appointments are stored.

**There is no Clinic model yet.** The system serves one clinic, so a Clinic table would add nothing today. See 1.12 for how it would be added.

**Relationships**

- A Doctor has many WorkingHours and many Appointments.
- A Patient has many Appointments.
- The Appointment is what connects a patient to a doctor. A doctor does not directly "have" patients; they are linked through appointments.

**Rules enforced by the database**

- Only one *booked* appointment per doctor and start time (`unique_booked_slot_per_doctor`, a partial unique constraint, see 1.6).
- An appointment must end after it starts.
- One working window per doctor per weekday, and it must start before it ends.




### 1.5 How availability is calculated

`GET /doctors/{id}/availability?date=YYYY-MM-DD`

1. Find the doctor (404 if not found) and validate the date (400 if invalid).
2. Look up the doctor's `WorkingHours` for that date's weekday. No row means no slots (an empty list).
3. Cut the working window into 30-minute start times.
4. Remove every start time that already has an appointment with `status = booked` for that doctor.
5. Remove start times that are already in the past.
6. Return what is left.

Because cancelled appointments are ignored in step 4, cancelling frees the slot automatically, with no extra bookkeeping. Also, booking and availability share the same slot calculation.

### 1.6 Preventing double booking

Two patients may try to book the same slot at the same instant. A check in code alone is not enough: both requests can check, both see the slot as free, and both save.

The design therefore uses **two layers**:

1. **A check in code**, so the common case gets a friendly, specific error message.
2. **A partial unique constraint in PostgreSQL**: only one appointment with `status = booked` may exist for the same `(doctor, start_time)`. The constraint applies only to booked appointments, so a cancelled one never blocks a rebooking. The write runs inside `transaction.atomic()`. If the database rejects the second save, the API converts the database error into a clean `409 Conflict`.
3. **Cancel and reschedule** lock the appointment's row (`select_for_update`) inside a transaction, so two simultaneous changes to the same appointment cannot both succeed. A reschedule re-checks the new slot, and the same database constraint protects it. If two requests race for the same new slot, the database rejects the second and the API returns `409`.

The code check is for good error messages; the constraint is what guarantees correctness.


### 1.7 Time handling

- The clinic is in Nairobi, so the project time zone is `Africa/Nairobi` (EAT, UTC+3, and of course no daylight saving).
- Django stores timestamps in UTC (`USE_TZ = True`) and converts to EAT for the API.
- The API accepts and returns ISO 8601 timestamps with an offset, e.g. `2027-01-05T10:00:00+03:00`.
- "Not in the past" compares the requested start time to the current time. The booking function takes `now` as a parameter, so tests can control the clock without depending on the real one.
-- A `start_time` sent without an offset (for example `2027-01-05T10:00:00`) is read as Nairobi time. Working hours and the 30-minute boundaries are always checked in Nairobi time.

### 1.8 Validation and error handling

Every error uses the same JSON shape:

```json
{ "error": { "code": "slot_taken", "message": "That slot is already booked." } }
```

| Situation | Status | Error code |
|---|---|---|
| Appointment created | `201` | |
| Availability returned; cancel or reschedule succeeded | `200` | |
| Missing or badly formatted fields | `400` | `validation_error` |
| Malformed JSON | `400` | `parse_error` |
| Time in the past | `400` | `slot_in_past` |
| Not on a 30-minute boundary | `400` | `slot_not_on_boundary` |
| Outside the doctor's working hours (including days they don't work) | `400` | `outside_working_hours` |
| Cancelling or rescheduling an appointment that has already started or passed | `400` | `appointment_in_past` |
| Rescheduling to the time it already has | `400` | `same_slot` |
| Doctor, patient or appointment not found | `404` | `not_found` |
| Slot already taken | `409` | `slot_taken` |
| Cancelling an already-cancelled appointment | `409` | `already_cancelled` |
| Rescheduling a cancelled appointment | `409` | `appointment_cancelled` |
| Wrong HTTP method | `405` | `method_not_allowed` |

A booking is validated in this order: the input shape is valid, the doctor and patient exist, the time is not in the past, the time is one of the doctor's available slots (inside working hours and on a 30-minute boundary), and the slot is not already taken.
Validation errors also carry a `details` field naming each bad field:

```json
{ "error": { "code": "validation_error", "message": "The request data is invalid.",
             "details": { "reason": ["This field is required."] } } }
```

Unknown addresses and unexpected server errors also return this JSON shape instead of an HTML page, with codes `not_found` and `server_error`. Django only does this when `DEBUG` is off, as it is in production.

### 1.9 Code structure

```
Clinic-Booking-System/
├── manage.py
├── config/                  # settings, root URLs, JSON 404 and 500 handlers
├── clinic/                  # the Django app
│   ├── models.py            # data and the database constraints
│   ├── serializers.py       # input shape validation
│   ├── views.py             # HTTP in, HTTP out
│   ├── urls.py
│   ├── services/
│   │   ├── availability.py  # works out free slots
│   │   └── booking.py       # book, cancel, reschedule rules
│   ├── exceptions.py        # custom errors and the error response format
│   ├── admin.py
│   ├── migrations/
│   ├── management/commands/seed_clinic.py
│   └── tests/
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh            # runs migrate and seed, then starts Gunicorn
├── requirements.txt
├── .env.example
├── .dockerignore
├── .gitattributes
├── .github/workflows/
└── README.md
```

### 1.10 Key decisions and trade-offs

| Decision | Alternative I considered | Why I chose this | What I give up |
|---|---|---|---|
| **Calculate free slots** from working hours; store only appointments | Store every slot as a row | Far less data. Changing a doctor's hours is just editing one row. No job needed to generate future slots. | The availability logic must be written carefully, and double booking must be guarded in the database (see 1.6). |
| **Database constraint + code check** | Code check only | Closes the race condition between two simultaneous requests. | Slightly more complex setup and the need to translate database errors into API errors. |
| **Keep cancelled appointments** (status field) | Delete them | Keeps history, and makes "already cancelled" easy to detect and report. | The table grows, and queries must always filter on status. |
| **UUID ids** | Sequential integers | IDs cannot be guessed in sequence and do not reveal how many records exist. This is *not* a substitute for authentication. | URLs are longer and harder to type. |
| **Reschedule by updating the same appointment** | Cancel the old one and create a new one | Simple, and the database constraint protects the new slot. | The history of the old time is lost. |
| **Modular monolith** | Microservices | One small clinic does not justify the overhead of several services. | Everything deploys together. |
| **No authentication** | API key or token login | The assessment does not ask for it, and it would add a lot of scope. | Anyone who knows an appointment ID can cancel it (see 1.11). |
| **Django** | Go | Django gives me an ORM, migrations, an admin site, validation and test tooling for a relational CRUD API, so my time goes into the booking rules and tests instead of assembling those pieces. Go could have done the job. | I do not show Go in this submission, and I give up Go's performance headroom, which a clinic this size does not need. I am also less familiar with Django, which costs learning time. |
| **Railway** (app and PostgreSQL) | Render, Fly.io, AWS, GCP, Azure | No payment card needed, runs my Dockerfile, and its database does not expire after 30 days like Render's free one. Fly.io needed a card, and I could not create AWS, GCP or Azure accounts in the time available. | Free-plan services sleep when idle, and the monthly credit can run out and stop the services until the next cycle. No region choice. |
| **A booking is valid only if the time is one of the slots the availability calculation produces** | Separate checks for hours, slot boundaries and format | One slot calculation is shared by booking and availability, so the two can never disagree. | The error messages need care so the client still learns why a time was rejected (in the past, outside working hours, or taken). |
| **Docker for local and deployed runs** | The platform's own Python build | A reviewer runs the app with one command, and the image I test is the image that runs in production. | A Dockerfile to write and maintain. |
| **Deploy through Railway's GitHub integration, after CI passes** | Deploying from the workflow with the Railway CLI | Fewer moving parts, and no deploy token stored in GitHub. | The deploy rule lives in a Railway setting rather than in the workflow file. TODO: confirm the setting in the dashboard. |
| **Lock the appointment row** on cancel and reschedule | No locking | Two simultaneous changes to the same appointment cannot both succeed. | A little more code, and the row is briefly locked. |
| **One error format everywhere**, including unknown addresses and server errors | Django's default HTML error pages | Clients only ever need to parse one shape. | A custom exception handler to maintain. |
| **Booking rules in a service layer**, separate from the views | Rules inside the views | The rules can be tested directly, without HTTP. | One extra layer to read through. |


### 1.11 Assumptions (the ambiguities, and what I decided)

| # | Ambiguity | Decision | Status |
|---|---|---|---|
| 1 | Where do patients come from? | Created by the seed command or the admin. `POST /appointments` takes a `patient_id`. | Decided |
| 2 | How long is a slot? | 30 minutes, fixed as a constant in settings. | Decided |
| 3 | Is there a frontend? | No. The assessment asks for an API only. | Decided  |
| 4 | Login or authentication? | None. The assessment does not require it. In production I would add token authentication so that patients can only act on their own appointments. | Proposed |
| 5 | Working hours | Each doctor has one working window per weekday, with no lunch breaks. The seed data gives different doctors different days and hours (for example Mon-Fri 09:00-17:00, Mon-Fri 08:00-16:00, Mon-Fri 09:00-13:00, Tue-Sat 10:00-18:00, Mon-Thu 09:00-17:00). | Decided |
| 6 | Must a booking start exactly on :00 or :30? | Yes. Other times are rejected with `400`. | Decided |
| 7 | Is the cancel reason required? | Yes, up to 500 characters. Empty, blank or missing returns `400`. | Decided |
| 8 | Can an appointment in the past be cancelled or rescheduled? | No. Returns `400`. | Decided |
| 9 | Can a reschedule change the doctor? | No. The same doctor only. | Decided |
| 10 | Can a reschedule go to the same slot it already has? | No. Returns `400`. | Decided |
| 11 | Availability for a past date, a day the doctor does not work, or a doctor that does not exist | Past date or non-working day: `200` with an empty list. Unknown doctor: `404`. | Proposed |
| 12 | Can a patient hold two appointments at the same time with different doctors? | TODO: decide | Open |
| 13 | How far ahead can someone book? | TODO: decide whether to set a limit | Open |
| 14 | If a doctor's hours change, what happens to appointments already booked outside the new hours? | They stay booked. Changing hours only affects future availability calculations. | Proposed |
| 15 | Which times does the bonus 1-hour rule apply to? | TODO: decide whether it also applies to rescheduling | Open |
| 16 | Do cancelled appointments appear in a patient's upcoming list (bonus endpoint)? | No. Only booked appointments. | Proposed |
| 17 | Phone number format | Kenyan mobile numbers only: `07...` or `01...` (10 digits), or `+2547...` or `+2541...` (13 characters). Stored as entered. A production system would normalise everything to the `+254` form. | Decided |
| 18 | Time sent without an offset | Read as Nairobi time. | Decided |
| 19 | Test data | All doctors and patients in the seed data are fictional, including the phone numbers. | Decided |

### 1.12 Growth

If the clinic grew to 50 doctors or several branches, I would **keep the monolith** and add:

- a **Clinic/Branch** model linking doctors to a branch,
- per-doctor and per-branch hours, including holidays and leave,
- database indexes on `(doctor, start_time)`,
- caching for availability results,
- background jobs for reminders and notifications,
- authentication and permissions.

Splitting into services is a later step, driven by team size or load, not by this scale.

---

## 2. Running locally

**Prerequisites:** Git, and Docker Desktop (running) with Docker Compose. On Windows, use Git Bash.

```bash
git clone <repo-url>
cd Clinic-Booking-System
cp .env.example .env
docker compose up --build
```

`.env.example` already holds working values for local use. When the container starts, it creates the database tables and loads the demo data (5 doctors, their working hours and 5 patients) automatically. The API is then at `http://localhost:8000`.

Check it is running:

```bash
curl http://localhost:8000/health/
```

To use the Django admin (to browse doctors, patients and appointments), create a login in a second terminal:

```bash
docker compose exec web python manage.py createsuperuser
```

Then open `http://localhost:8000/admin/`.

**Run the tests** (TODO: confirm once the tests exist)

```bash
docker compose exec web python manage.py test
```

> TODO: follow these steps once from a fresh clone before submitting.

## 3. API reference

Endpoints marked *built* were tested by hand with curl. Endpoints marked *planned* are not built yet.

### `POST /appointments`: book a slot

```json
{
  "id": "<uuid>",
  "doctor_id": "<uuid>",
  "patient_id": "<uuid>",
  "start_time": "2027-01-05T10:00:00+03:00",
  "end_time": "2027-01-05T10:30:00+03:00",
  "status": "booked",
  "cancel_reason": "",
  "cancelled_at": null
}
```

Errors: `400` (`validation_error`, `slot_in_past`, `slot_not_on_boundary`, `outside_working_hours`), `404` (`not_found`, for an unknown doctor or patient), `409` (`slot_taken`). See 1.8.

Example:

```bash
curl -X POST http://localhost:8000/appointments \
  -H "Content-Type: application/json" \
  -d '{"doctor_id":"<uuid>","patient_id":"<uuid>","start_time":"2027-01-05T10:00:00+03:00"}'
```

`201 Created`

```json
{
  "id": "<uuid>",
  "doctor_id": "<uuid>",
  "patient_id": "<uuid>",
  "start_time": "2027-01-05T10:00:00+03:00",
  "end_time": "2027-01-05T10:30:00+03:00",
  "status": "booked"
}
```

Errors: `400`, `404`, `409` (see 1.8).

### `GET /doctors/{id}/availability?date=2027-01-05`: free slots

`200 OK`

```json
{
  "doctor_id": "<uuid>",
  "date": "2027-01-05",
  "slots": [
    { "start_time": "2027-01-05T09:00:00+03:00", "end_time": "2027-01-05T09:30:00+03:00" },
    { "start_time": "2027-01-05T09:30:00+03:00", "end_time": "2027-01-05T10:00:00+03:00" }
  ]
}
```

### `PATCH /appointments/{id}/cancel`: cancel

`200 OK` returns the updated appointment. It stays with the same doctor, and its old slot is free again. The new slot is validated exactly like a fresh booking.

Errors: `400` (`validation_error`, `slot_in_past`, `slot_not_on_boundary`, `outside_working_hours`, `appointment_in_past`, `same_slot`), `404` (`not_found`), `409` (`slot_taken`, `appointment_cancelled`).

### `PATCH /appointments/{id}/reschedule`: move to a new slot
`200 OK` returns the appointment with `"status": "cancelled"`, the `cancel_reason` and a `cancelled_at` time. The `reason` is required (up to 500 characters). The slot becomes bookable again.

Errors: `400` (`validation_error` for a missing or blank reason, or `appointment_in_past`), `404` (`not_found`), `409` (`already_cancelled`).

### Bonus (TODO)

- `GET /patients/{id}/appointments`: upcoming booked appointments, sorted by date.
- Block bookings that start within 1 hour of now.

---

## 4. Testing

The tests focus on the booking rules. They prove that:

- [ ] a free slot can be booked
- [ ] a taken slot is rejected (`409`)
- [ ] a time in the past is rejected
- [ ] a time outside working hours is rejected
- [ ] a time that is not on a :00 or :30 boundary is rejected
- [ ] cancelling frees the slot so it can be booked again
- [ ] cancelling an already-cancelled appointment is rejected
- [ ] rescheduling frees the old slot and validates the new one like a fresh booking
- [ ] rescheduling a cancelled appointment is rejected
- [ ] availability hides booked slots and shows cancelled ones again
- [ ] error responses use the correct status codes and the standard error shape

Django creates a temporary test database for each run. In CI, the tests run against a PostgreSQL container so the partial unique constraint is tested on the real database.

---

## 5. Deployment and CI/CD

| | |
|---|---|
| **Public URL** | TODO |
| **Hosting provider** | Railway (app and PostgreSQL database in one project) |
| **Branch that triggers deployment** | `main` |
| **Pull request check** | Tests run on every pull request. A merge is blocked unless they pass (branch protection on `main`). |

**What the pipeline does** (confirm against the real workflow file and the Railway settings):

1. **On every pull request:** GitHub Actions builds the project, starts a PostgreSQL service, and runs the tests.
2. **On merge to `main`:** the same tests run on `main`. Railway is connected to the repository and watches `main`, with its **Wait for CI** setting turned on, so it deploys only after the GitHub Actions run succeeds. If the tests fail, nothing deploys.

I used Railway's GitHub integration instead of deploying from the workflow with the Railway CLI, because it has fewer moving parts and needs no deploy token in GitHub.

**Configuration:** secrets and settings come from environment variables. Locally they live in a git-ignored `.env`, and `.env.example` lists the names. On Railway they are service variables in the dashboard:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django's signing key. A different, random value from my local one. |
| `DEBUG` | `False` in production. |
| `ALLOWED_HOSTS` | `.up.railway.app` |
| `CSRF_TRUSTED_ORIGINS` | `https://*.up.railway.app` |
| `DATABASE_URL` | A reference to the Railway PostgreSQL service's connection string. |

The app and the database must be in the **same Railway project and environment**. The app reaches the database through Railway's private network, and that address only resolves between services in the same project.

**Database setup on deploy:** `entrypoint.sh` runs `python manage.py migrate` and then `python manage.py seed_clinic` before starting Gunicorn. The seed command only creates records that do not already exist, so it is safe on every deploy, and if the database is ever lost, redeploying rebuilds it.

**Known limitations of the host:**

- On the Free plan, services sleep when idle, so the first request after a quiet period may be slow while the app wakes up.
- The app and the database share one monthly usage credit. If it runs out, the services stop until the next billing cycle. TODO: note the actual usage after a week.
- The Free plan does not offer a custom domain or a choice of region, so the URL is the one Railway generates. TODO: confirm in the dashboard.
- Because my account is on the 30-day trial, the app does not sleep for now. After the trial it may, and the first request can be slow.

## 6. AI reflection

**1. What did I use AI for across the four sections?**

- Section 1 (design):
- Section 2 (API):
- Section 3 (deployment and CI/CD):
- Section 4 (this reflection): 

**2. One example where an AI suggestion improved my work. What did I prompt it with?**

TODO

**3. One example where AI output was wrong or incomplete, and how I caught it.**

TODO

**4. Two decisions I made without AI, and why I trusted my own judgment.**

1. Two decisions I made without AI: the switch from Go to Django (your decision, and your reasoning), and the phone number rule (Kenyan format, 10 to 13 characters). 
