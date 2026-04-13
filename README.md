# Hospital Backend

Phase 0 through Phase 11 foundation for a multi-tenant hospital management backend.

Progress tracking is maintained in `IMPLEMENTATION_TRACKER.md`.

## Run locally

1. Copy `.env.example` to `.env`
2. Start services:
   - `docker compose up --build`
3. Open:
   - API docs: `http://localhost:8000/docs`
   - Health: `http://localhost:8000/api/v1/health`

## Scope implemented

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

- Bootstrap one tenant admin:
  - `POST /api/v1/auth/bootstrap`
- Login for tokens:
  - `POST /api/v1/auth/login`

Test:

- Call `GET /api/v1/users/me` with `Authorization: Bearer <access_token>`
- Validate refresh rotation via `POST /api/v1/auth/refresh`
- Validate logout via `POST /api/v1/auth/logout`
- Validate tenant scoping by setting `X-Tenant-Id` header on scoped endpoints

### Phase 2 - admin masters and configuration

Run:

- `alembic upgrade head` (applies `20260413_0002`)
- Authenticate and use:
  - `Authorization: Bearer <access_token>`
  - `X-Tenant-Id: <tenant_uuid>`

Test:

- Tenant settings:
  - `GET /api/v1/tenant-settings`
  - `PATCH /api/v1/tenant-settings`
- Facilities and departments:
  - `POST /api/v1/facilities`
  - `GET /api/v1/facilities`
  - `POST /api/v1/departments/{facility_id}`
  - `GET /api/v1/departments/{facility_id}`
- Wards, rooms, beds:
  - `POST /api/v1/wards`, `GET /api/v1/wards`
  - `POST /api/v1/rooms`, `GET /api/v1/rooms/{ward_id}`
  - `POST /api/v1/beds`, `GET /api/v1/beds/{room_id}`
- Catalogs:
  - `POST /api/v1/catalog/services`, `GET /api/v1/catalog/services`
  - `POST /api/v1/pharmacy/medicines`, `GET /api/v1/pharmacy/medicines`
  - `POST /api/v1/lab/tests`, `GET /api/v1/lab/tests`
- Doctor schedule:
  - `POST /api/v1/appointments/schedules`
  - `GET /api/v1/appointments/schedules`

### Phase 3 - patient management

Run:

- `alembic upgrade head` (applies `20260414_0003`)
- Authenticate and use:
  - `Authorization: Bearer <access_token>`
  - `X-Tenant-Id: <tenant_uuid>`

Test:

- Register patient:
  - `POST /api/v1/patients/`
- Update patient:
  - `PATCH /api/v1/patients/{patient_id}`
- Search patient:
  - `GET /api/v1/patients/search?q=<name|phone|mrn>`
- Timeline:
  - `GET /api/v1/patients/{patient_id}/timeline`

### Phase 4 - appointment and scheduling

Run:

- `alembic upgrade head` (applies `20260414_0004`)
- Authenticate and use:
  - `Authorization: Bearer <access_token>`
  - `X-Tenant-Id: <tenant_uuid>`

Test:

- Doctor schedules:
  - `POST /api/v1/appointments/schedules`
  - `GET /api/v1/appointments/schedules`
- Appointment booking:
  - `POST /api/v1/appointments/`
- Appointment changes:
  - `PATCH /api/v1/appointments/{appointment_id}/reschedule`
  - `PATCH /api/v1/appointments/{appointment_id}/confirm`
  - `PATCH /api/v1/appointments/{appointment_id}/cancel`
  - `PATCH /api/v1/appointments/{appointment_id}/arrive`
  - `PATCH /api/v1/appointments/{appointment_id}/no-show`
- Daily list:
  - `GET /api/v1/appointments/daily?appointment_date=YYYY-MM-DD`

### Phase 5 - encounters and prescriptions

Run:

- `alembic upgrade head` (applies `20260414_0005`)
- Authenticate and use:
  - `Authorization: Bearer <access_token>`
  - `X-Tenant-Id: <tenant_uuid>`

Test:

- Create encounter:
  - `POST /api/v1/encounters/`
- Update encounter:
  - `PATCH /api/v1/encounters/{encounter_id}`
- Printable summary:
  - `GET /api/v1/encounters/{encounter_id}/printable`

### Phase 6 - admissions and bed management

Run:

- `alembic upgrade head` (applies `20260414_0006`)

Test:

- Admit:
  - `POST /api/v1/admissions`
- Transfer:
  - `PATCH /api/v1/admissions/{admission_id}/transfer`
- Discharge:
  - `PATCH /api/v1/admissions/{admission_id}/discharge`
- Current admissions:
  - `GET /api/v1/admissions/current`

### Phase 7 - billing workflow

Run:

- `alembic upgrade head` (applies `20260414_0007`)

Test:

- Services:
  - `POST /api/v1/catalog/services`
  - `GET /api/v1/catalog/services`
- Invoice:
  - `POST /api/v1/invoices`
  - `GET /api/v1/invoices`
- Payment:
  - `POST /api/v1/invoices/{invoice_id}/payments`
- Refund:
  - `POST /api/v1/payments/{payment_id}/refund`

### Phase 8 - pharmacy workflow

Run:

- `alembic upgrade head` (applies `20260414_0008`)

Test:

- Stock-in:
  - `POST /api/v1/pharmacy/stock-in`
- Dispense:
  - `POST /api/v1/pharmacy/dispense`
- Alerts:
  - `GET /api/v1/pharmacy/stock/alerts`

### Phase 9 - lab workflow

Run:

- `alembic upgrade head` (applies `20260414_0009`)

Test:

- Lab order:
  - `POST /api/v1/lab/orders`
- Status:
  - `PATCH /api/v1/lab/orders/{order_id}/status`
- Result:
  - `POST /api/v1/lab/orders/{order_id}/results/{item_id}`
- Report:
  - `POST /api/v1/lab/orders/{order_id}/report`

### Phase 10 - notifications

Run:

- `alembic upgrade head` (applies `20260414_0010`)

Test:

- Template:
  - `POST /api/v1/notifications/whatsapp/templates`
- Preference:
  - `POST /api/v1/notifications/whatsapp/preferences`
- Send:
  - `POST /api/v1/notifications/whatsapp/send`

### Phase 11 - reporting and hardening

Run:

- `alembic upgrade head` (applies `20260414_0011`)

Test:

- Dashboard:
  - `GET /api/v1/reports/dashboard`
- Bed occupancy:
  - `GET /api/v1/reports/bed-occupancy`
- Low stock:
  - `GET /api/v1/reports/low-stock`

### Post-phase API contract hardening

What was standardized:

- Status enums are centralized and reusable across modules.
- Error code catalog is centralized for stable API error semantics.
- List endpoints now have a shared pagination contract (`page`, `page_size`, metadata envelope).

Endpoints updated with pagination metadata:

- `GET /api/v1/appointments/schedules`
- `GET /api/v1/appointments/daily`
- `GET /api/v1/patients/search`
- `GET /api/v1/invoices`
- `GET /api/v1/facilities`
- `GET /api/v1/departments/{facility_id}`
- `GET /api/v1/wards`
- `GET /api/v1/rooms/{ward_id}`
- `GET /api/v1/beds/{room_id}`
- `GET /api/v1/admissions/current`
- `GET /api/v1/pharmacy/medicines`
- `GET /api/v1/pharmacy/stock/alerts`
- `GET /api/v1/lab/tests`
- `GET /api/v1/reports/low-stock`

List query contract now standardized on these endpoints:

- `search` (optional)
- `sort_by` (optional; endpoint-specific allowed fields)
- `sort_order` (`asc` or `desc`)
- `page` and `page_size`

Release-readiness cleanup completed:

- Replaced several remaining route-level literal error codes with shared `ErrorCodes`.
- Aligned additional status literals to shared enums for admissions, lab, and notifications.
- Re-validated lints after cleanup.
