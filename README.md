# Clinic Booking API

A REST API for a small clinic with five doctors. Patients can see which 30-minute slots are free for a doctor on a given day, book one, cancel it, or move it to another slot. Built as a take-home assessment for an Implementation Engineer role.

| | |
|---|---|
| **Live URL** | TODO: add after deployment (it will look like `https://<app-name>.fly.dev`) |
| **API docs** | This README (see [API reference](#3-api-reference)) |
| **Deploy branch** | `main` (see [Deployment and CI/CD](#5-deployment-and-cicd)) |

---

## 1. System design

### 1.1 The problem, in my own words

A clinic has 5 doctors. Each has set working hours and sees patients in 30-minute slots. A patient must be able to:

1. see which slots are free for a doctor on a given date
2. book one of those slots
3. cancel a booked slot
4. reschedule it i.e if it is cancelled,it is bookable again

Once a slot is booked, nobody else can take it. If it is cancelled, it becomes bookable again. The clinic is small now, but there is a plan to scale. The design should not block growth.

### 1.2 Technology choices and why

| Layer | Choice | Why |
|---|---|---|
| Language / framework | **Python, Django + Django REST Framework (DRF)** | Django gives me a mature ORM, migrations, an admin site for managing doctors and patients, and security defaults (SQL injection protection through the ORM, XSS and CSRF protections, password hashing). DRF adds the JSON API layer: serializers, validation and consistent error responses. |
| Database | **PostgreSQL** | The data is structured and relational (doctors, patients, appointments). Postgres supports the one feature this design leans on most: a *partial unique constraint* that stops double booking at the database level. |
| Packaging | **Docker + docker-compose** | A reviewer can run the app and database with one command, and the same image is deployed. |
| Web server | **Gunicorn** | Django's built-in server is for development only. |
| CI/CD | **GitHub Actions** | Tests run on every pull request, and a merge to `main` deploys. |
| Hosting | **Fly.io** (app) and **Fly.io Managed Postgres** (database) | Gives a public URL, deploys my Docker image directly, and lets me choose the region. |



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


**Why Fly.io?** The assessment lists several providers. I chose Fly.io because the app is already packaged as a Docker image, and Fly.io deploys Docker images directly, so what I run locally is what runs in production. It also lets me choose the region, and it has a Johannesburg region on the same continent as Kenya. I also considered Render and Railway. Render is simpler to set up, but its free PostgreSQL database expires after 30 days, and a reviewer may open my link after that. The trade-offs of Fly.io are:

- It is more technical to set up than Render.
- It has no free tier. A credit card must be on file to keep the app running beyond the 7-day trial, and the first $5 of usage each month is covered. Usage beyond that is billed.
- Its Managed Postgres is not offered in the Johannesburg region, so I must pick a region where the app and the database can run together.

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
| **Patient** | `id` (UUID), `name`, `phone`, `email` | There is no patient-creation endpoint in the assessment, so patients are created by the seed command or the Django admin. |
| **WorkingHours** | `id`, `doctor` (FK), `weekday` (0-6), `start_time`, `end_time` | One row per doctor per working weekday. A doctor with no row for a weekday does not work that day. |
| **Appointment** | `id` (UUID), `doctor` (FK), `patient` (FK), `start_time`, `end_time`, `status` (`booked` or `cancelled`), `cancel_reason`, `cancelled_at`, `created_at`, `updated_at` | `end_time` is always `start_time` + 30 minutes. |

**Relationships**

- A Doctor has many WorkingHours and many Appointments.
- A Patient has many Appointments.
- The Appointment is what connects a patient to a doctor. A doctor does not directly "have" patients; they are linked through appointments.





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

The code check is for good error messages; the constraint is what guarantees correctness.

### 1.7 Time handling

- The clinic is in Nairobi, so the project time zone is `Africa/Nairobi` (EAT, UTC+3, and of course no daylight saving).
- **Proposed:** Django stores timestamps in UTC (`USE_TZ = True`) and converts to EAT for the API.
- The API accepts and returns ISO 8601 timestamps with an offset, e.g. `2027-01-05T10:00:00+03:00`.
- "Not in the past" compares the requested start time to the current time. The booking function takes `now` as a parameter, so tests can control the clock without depending on the real one.

### 1.8 Validation and error handling

Every error uses the same JSON shape:

```json
{ "error": { "code": "slot_taken", "message": "That slot is already booked." } }
```

| Situation | Status |
|---|---|
| Appointment created | `201` |
| Availability returned, cancel or reschedule succeeded | `200` |
| "Bad input: missing or badly formatted fields, a time in the past, or a time that is not one of the doctor's available slots | `400` |
| Doctor, patient or appointment not found | `404` |
| Slot already taken | `409` |
| Cancelling an already-cancelled appointment | `409` |
| Rescheduling a cancelled appointment | `409` |

A booking is validated in this order: patient and doctor exist, time format is valid and on a slot boundary, not in the past, inside the doctor's working hours, slot not already taken.

### 1.9 Code structure

```
clinic-booking-system/
├── manage.py
├── config/                  # settings and root URLs
├── clinic/                  # the Django app
│   ├── models.py            # data and the database constraint
│   ├── serializers.py       # input shape validation
│   ├── views.py             # HTTP in, HTTP out
│   ├── urls.py
│   ├── services/
│   │   ├── availability.py  # works out free slots
│   │   └── booking.py       # book, cancel, reschedule rules
│   ├── exceptions.py        # custom errors and the error response format
│   ├── admin.py
│   ├── management/commands/seed_clinic.py
│   └── tests/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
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
| **Reschedule by updating the same appointment** | Cancel the old one and create a new one | Simple, and the constraint protects the new slot. TODO: confirm this choice | The history of the old time is lost. |
| **Modular monolith** | Microservices | One small clinic does not justify the overhead of several services. | Everything deploys together. |
| **No authentication** | API key or token login | The assessment does not ask for it, and it would add a lot of scope. | Anyone who knows an appointment ID can cancel it (see 1.11). |
| **Django** | Go | I know Django well enough to focus on the design, tests and deployment. | I do not show Go skills here. |
| **Fly.io** for hosting, with Fly.io Managed Postgres | Render, Railway | Deploys my Docker image as it is, lets me pick the region, and runs a real PostgreSQL database that supports my partial unique constraint. Render's free database expires after 30 days. | No free tier and a credit card is required. More setup work than Render. |

### 1.11 Assumptions (the ambiguities, and what I decided)

| # | Ambiguity | Decision | Status |
|---|---|---|---|
| 1 | Where do patients come from? | Created by the seed command or the admin. `POST /appointments` takes a `patient_id`. | Decided |
| 2 | How long is a slot? | 30 minutes, fixed as a constant in settings. | Decided |
| 3 | Is there a frontend? | No. The assessment asks for an API only. | Decided  |
| 4 | Login or authentication? | None. The assessment does not require it. In production I would add token authentication so that patients can only act on their own appointments. | Proposed |
| 5 | Working hours | TODO: decide hours per doctor, weekends, and lunch breaks. | Open |
| 6 | Must a booking start exactly on :00 or :30? | Yes. Other times are rejected with `400`. | Proposed |
| 7 | Is the cancel reason required? | Yes. Empty or missing returns `400`. | Proposed |
| 8 | Can an appointment in the past be cancelled or rescheduled? | No. Returns `400`. | Proposed |
| 9 | Can a reschedule change the doctor? | No. The same doctor only. | Proposed |
| 10 | Can a reschedule go to the same slot it already has? | No. Returns `400`. | Proposed |
| 11 | Availability for a past date, a day the doctor does not work, or a doctor that does not exist | Past date or non-working day: `200` with an empty list. Unknown doctor: `404`. | Proposed |
| 12 | Can a patient hold two appointments at the same time with different doctors? | TODO: decide | Open |
| 13 | How far ahead can someone book? | TODO: decide whether to set a limit | Open |
| 14 | If a doctor's hours change, what happens to appointments already booked outside the new hours? | They stay booked. Changing hours only affects future availability calculations. | Proposed |
| 15 | Which times does the bonus 1-hour rule apply to? | TODO: decide whether it also applies to rescheduling | Open |
| 16 | Do cancelled appointments appear in a patient's upcoming list (bonus endpoint)? | No. Only booked appointments. | Proposed |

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

> TODO: verify every command below once the code exists, from a fresh clone.

**Prerequisites:** Docker and Docker Compose, and Git.

```bash
git clone <repo-url>
cd clinic-booking-api
cp .env.example .env
docker compose up --build
```

In a second terminal, create the tables and seed the data:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_clinic
```

The API is then at `http://localhost:8000`.

**Run the tests**

```bash
docker compose exec web python manage.py test
```

---

## 3. API reference

> TODO: replace the planned examples with real responses once the endpoints work.

### `POST /appointments`: book a slot

```json
{
  "doctor_id": "<uuid>",
  "patient_id": "<uuid>",
  "start_time": "2027-01-05T10:00:00+03:00"
}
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

```json
{ "reason": "Patient is unwell" }
```

`200 OK` returns the appointment with `"status": "cancelled"`. Returns `409` if it is already cancelled.

### `PATCH /appointments/{id}/reschedule`: move to a new slot

```json
{ "start_time": "2027-01-06T11:00:00+03:00" }
```

`200 OK` returns the updated appointment. The new slot is validated like a fresh booking. Returns `409` if the appointment is cancelled.

### Bonus (TODO: build or remove)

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
| **Hosting provider** | Fly.io (app) and Fly.io Managed Postgres (database) |
| **Region** | TODO: choose one where both the app and the database can run (check `fly platform regions` and the Managed Postgres docs) |
| **Branch that triggers deployment** | `main` |
| **Pull request check** | Tests run on every pull request. A merge is blocked unless they pass (branch protection on `main`). |

**What the pipeline does** (TODO: confirm against the real workflow file):

1. **On every pull request:** build the project, start a PostgreSQL service, run the tests.
2. **On merge to `main`:** run the tests again, then deploy to Fly.io with `fly deploy`, authenticated by a Fly.io deploy token stored as a GitHub Actions secret (`FLY_API_TOKEN`). If the tests fail, nothing deploys.

**Configuration:** secrets such as the database password and Django secret key come from environment variables. Locally they live in a git-ignored `.env`; `.env.example` lists the variable names. On Fly.io they are set as Fly secrets (`fly secrets set`), and the deploy token used by the pipeline is stored as a GitHub Actions secret.

**Database setup on deploy:** the tables are created by running `python manage.py migrate` as a Fly.io release command, which runs on every deploy before the new version starts (configured in `fly.toml`). The seed data is loaded once after the first deploy by running `python manage.py seed_clinic` on the app. TODO: confirm both against the real `fly.toml` and the commands you actually ran.

**Known limitations of the host:**

- Fly.io has no free tier. A credit card must be on file, and the first $5 of usage each month is covered. Usage beyond that is billed. TODO: note the actual monthly cost once deployed.
- The app's Machine can stop when idle and start again on the next request, so the first request after a quiet period may be slow. TODO: confirm against the settings in `fly.toml`.
- The $4 Developer Postgres plan is small (256 MB of memory, 20 connections, daily backups without point-in-time restore) and it pauses when it has no client connections, so the first request after a pause can also be slow.
- Managed Postgres is not offered in the Johannesburg region, so the app and database run in TODO (region).

---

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

1. TODO
2. TODO