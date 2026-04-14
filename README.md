# Hospital Backend

A comprehensive multi-tenant hospital management SaaS backend built with FastAPI, PostgreSQL, Redis, and Celery. 

Progress tracking is maintained in `IMPLEMENTATION_TRACKER.md`. Detailed phase progress is listed at the end of this document.

---

## Architecture & Services

This project is composed of several independent services working together:

1. **API (`api`)**: 
   The core FastAPI application serving the RESTful API. It handles all incoming HTTP requests, performs business logic, queries the database, and pushes background tasks to the message broker.
2. **Background Worker (`worker`)**: 
   A Celery worker process. It listens to the Redis message broker for background tasks (e.g., sending WhatsApp notifications, delayed appointment reminders, or heavy report generation) and executes them asynchronously.
3. **Database (`db`)**: 
   PostgreSQL 16 acts as the primary persistent data store for all entities including tenants, users, patients, billing, and clinical data.
4. **Cache/Broker (`redis`)**: 
   Redis 7 acts as the message broker for Celery background tasks and can be used for application-level caching.

---

## How to Run Locally

### Running Everything via Docker (Recommended)

The easiest way to run the entire stack is using Docker Compose:

1. **Environment Setup**:
   Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
   *Edit `.env` if you need to customize ports or credentials.*

2. **Start Services**:
   ```bash
   docker compose up --build
   ```
   *Add `-d` to run in detached mode.*

3. **Run Database Migrations**:
   In a new terminal window, apply the database migrations:
   ```bash
   docker compose exec api alembic upgrade head
   ```

4. **Verify**:
   - API docs: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Health check: [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)

### Running Services Independently (For Development)

If you prefer to run the API and Worker directly on your host machine for easier debugging:

1. **Start Backing Services**:
   Start only PostgreSQL and Redis using Docker:
   ```bash
   docker compose up -d db redis
   ```
2. **Install Python Dependencies**:
   Ensure you have Python 3.12+ installed, then set up a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -e .[dev]
   ```
3. **Run Database Migrations**:
   ```bash
   alembic upgrade head
   ```
4. **Run the API Service**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
5. **Run the Worker Service**:
   Open a separate terminal, activate the virtual environment, and run:
   ```bash
   celery -A workers.celery_app.celery_app worker --loglevel=info
   ```

---

## Production Deployment Guide

Deploying this stack to production requires separating the stateful components (DB, Redis) from the stateless components (API, Worker) for scalability and reliability.

### 1. Infrastructure Preparation
- **Database**: Use a managed PostgreSQL service (e.g., AWS RDS, GCP Cloud SQL, or Azure Database). Ensure high availability (Multi-AZ) and automated backups are enabled.
- **Message Broker / Cache**: Use a managed Redis service (e.g., AWS ElastiCache, GCP Memorystore).
- **Environment Variables**: Use a secure secrets manager (AWS Secrets Manager, Hashicorp Vault, or GitHub Secrets) to store `.env` variables securely. **Change all default passwords and secret keys.**

### 2. Containerization
The project includes a `Dockerfile`.
- Build and push the Docker image to a container registry (e.g., AWS ECR, Docker Hub, GCP Artifact Registry) during your CI/CD pipeline:
  ```bash
  docker build -t your-registry/hospital-backend:latest .
  docker push your-registry/hospital-backend:latest
  ```

### 3. Deploying Stateless Services
Use a container orchestration platform (Kubernetes, AWS ECS, GCP Cloud Run) to deploy the API and Worker.
- **API Service**:
  - Expose via a Load Balancer.
  - Enable HTTPS (TLS termination at the load balancer).
  - Configure auto-scaling based on CPU/Memory or HTTP traffic.
  - Command: `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4`
- **Worker Service**:
  - Run as a background service (no exposed ports).
  - Configure auto-scaling based on queue length (e.g., using KEDA if on Kubernetes).
  - Command: `celery -A workers.celery_app.celery_app worker --loglevel=info`

### 4. Database Migrations
Migrations should be executed automatically during the deployment pipeline (CD). 
- You can run this as a one-off task (e.g., a Kubernetes Job or ECS Standalone Task) immediately before the new API pods are rolled out:
  ```bash
  alembic upgrade head
  ```

### 5. Monitoring & Observability
- Setup centralized logging (e.g., ELK Stack, Datadog, AWS CloudWatch).
- Monitor `/api/v1/health` and `/api/v1/ready` endpoints via an uptime checker.
- Monitor Celery task success/failure rates.

---

## Scope Implemented

- FastAPI app skeleton with versioned router
- Settings, logging, database, and Redis wiring
- Celery app setup and example task
- Health and readiness endpoints
- Alembic baseline configuration
- Tenancy/IAM core models and initial migration
- Auth endpoints: bootstrap, login, refresh, logout
- Tenant scoping + permission dependency helpers
- Staff and role management starter endpoints
- Admin masters and setup APIs:
  - facilities/departments list + create
  - tenant settings get + update
  - wards/rooms/beds create + list
  - service catalog create + list
  - medicine master create + list
  - lab test catalog create + list
  - doctor schedule create + list
- Patient management APIs:
  - register and update patient
  - search patient by MRN/phone/name
  - duplicate warning during registration
  - patient timeline response scaffold
- Appointment and scheduling APIs:
  - appointment booking with schedule validation
  - reschedule, confirm, cancel, arrive, no-show transitions
  - queue token handling and daily list view
  - reminder task hook through Celery
- Encounter and prescription APIs:
  - create and update encounter
  - capture vitals and diagnosis text
  - prescription and lab order trigger from encounter
  - printable encounter summary output
- Admissions and bed management APIs:
  - admit, transfer, discharge workflows
  - active occupancy and current admission view
- Billing workflow APIs:
  - invoice creation with line items
  - payment, refund, and receipt generation
  - invoice list with due tracking
- Pharmacy workflow APIs:
  - stock-in and dispense
  - stock movement audit trail
  - low-stock alert endpoint
- Lab workflow APIs:
  - lab order creation and status updates
  - result entry and report upload
- Notification and reporting APIs:
  - WhatsApp template + send logging + consent checks
  - dashboard, occupancy, and low-stock reports
- API contract standardization:
  - shared status enums in `app/common/enums.py`
  - shared error catalog in `app/common/error_codes.py`
  - shared pagination/query helpers in `app/common/pagination.py`

---

## Phase-by-phase run and test guide

### Phase 0 - bootstrap

Run:
- `docker compose up --build`
- `alembic upgrade head`

Test:
- `GET /api/v1/health` returns `status=ok`
- `GET /api/v1/ready` shows dependency readiness

### Phase 1 - tenancy, auth, RBAC, audit

Run:
- Bootstrap one tenant admin: `POST /api/v1/auth/bootstrap`
- Login for tokens: `POST /api/v1/auth/login`

Test:
- Call `GET /api/v1/users/me` with `Authorization: Bearer <access_token>`
- Validate refresh rotation via `POST /api/v1/auth/refresh`
- Validate logout via `POST /api/v1/auth/logout`
- Validate tenant scoping by setting `X-Tenant-Id` header on scoped endpoints

### Phase 2 - admin masters and configuration

Run:
- `alembic upgrade head`
- Authenticate and use:
  - `Authorization: Bearer <access_token>`
  - `X-Tenant-Id: <tenant_uuid>`

Test:
- Tenant settings: `GET /api/v1/tenant-settings`, `PATCH /api/v1/tenant-settings`
- Facilities and departments: `POST /api/v1/facilities`, `GET /api/v1/facilities`, `POST /api/v1/departments/{facility_id}`, `GET /api/v1/departments/{facility_id}`
- Wards, rooms, beds: `POST /api/v1/wards`, `GET /api/v1/wards`, `POST /api/v1/rooms`, `GET /api/v1/rooms/{ward_id}`, `POST /api/v1/beds`, `GET /api/v1/beds/{room_id}`
- Catalogs: `POST /api/v1/catalog/services`, `GET /api/v1/catalog/services`, `POST /api/v1/pharmacy/medicines`, `GET /api/v1/pharmacy/medicines`, `POST /api/v1/lab/tests`, `GET /api/v1/lab/tests`
- Doctor schedule: `POST /api/v1/appointments/schedules`, `GET /api/v1/appointments/schedules`

### Phase 3 - patient management

Run:
- `alembic upgrade head`
- Authenticate and use headers as in Phase 2.

Test:
- Register patient: `POST /api/v1/patients/`
- Update patient: `PATCH /api/v1/patients/{patient_id}`
- Search patient: `GET /api/v1/patients/search?q=<name|phone|mrn>`
- Timeline: `GET /api/v1/patients/{patient_id}/timeline`

### Phase 4 - appointment and scheduling

Run:
- `alembic upgrade head`
- Authenticate and use headers.

Test:
- Doctor schedules: `POST /api/v1/appointments/schedules`, `GET /api/v1/appointments/schedules`
- Appointment booking: `POST /api/v1/appointments/`
- Appointment changes: `PATCH /api/v1/appointments/{appointment_id}/reschedule/confirm/cancel/arrive/no-show`
- Daily list: `GET /api/v1/appointments/daily?appointment_date=YYYY-MM-DD`

### Phase 5 - encounters and prescriptions

Run / Test:
- Create & Update encounter: `POST /api/v1/encounters/`, `PATCH /api/v1/encounters/{encounter_id}`
- Printable summary: `GET /api/v1/encounters/{encounter_id}/printable`

### Phase 6 - admissions and bed management

Run / Test:
- Admit: `POST /api/v1/admissions`
- Transfer: `PATCH /api/v1/admissions/{admission_id}/transfer`
- Discharge: `PATCH /api/v1/admissions/{admission_id}/discharge`
- Current admissions: `GET /api/v1/admissions/current`

### Phase 7 - billing workflow

Run / Test:
- Invoice: `POST /api/v1/invoices`, `GET /api/v1/invoices`
- Payment: `POST /api/v1/invoices/{invoice_id}/payments`
- Refund: `POST /api/v1/payments/{payment_id}/refund`

### Phase 8 - pharmacy workflow

Run / Test:
- Stock-in: `POST /api/v1/pharmacy/stock-in`
- Dispense: `POST /api/v1/pharmacy/dispense`
- Alerts: `GET /api/v1/pharmacy/stock/alerts`

### Phase 9 - lab workflow

Run / Test:
- Lab order: `POST /api/v1/lab/orders`
- Status: `PATCH /api/v1/lab/orders/{order_id}/status`
- Result: `POST /api/v1/lab/orders/{order_id}/results/{item_id}`
- Report: `POST /api/v1/lab/orders/{order_id}/report`

### Phase 10 - notifications

Run / Test:
- Template: `POST /api/v1/notifications/whatsapp/templates`
- Preference: `POST /api/v1/notifications/whatsapp/preferences`
- Send: `POST /api/v1/notifications/whatsapp/send`

### Phase 11 - reporting and hardening

Run / Test:
- Dashboard: `GET /api/v1/reports/dashboard`
- Bed occupancy: `GET /api/v1/reports/bed-occupancy`
- Low stock: `GET /api/v1/reports/low-stock`

### Post-phase API contract hardening

What was standardized:
- Status enums are centralized and reusable across modules.
- Error code catalog is centralized for stable API error semantics.
- List endpoints now have a shared pagination contract (`page`, `page_size`, metadata envelope).

List query contract now standardized on these endpoints with properties:
- `search` (optional)
- `sort_by` (optional; endpoint-specific allowed fields)
- `sort_order` (`asc` or `desc`)
- `page` and `page_size`
