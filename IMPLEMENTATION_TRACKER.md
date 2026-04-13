# Implementation Tracker

This tracker is updated at the end of each phase with completed tasks and verification notes.

## Phase 0 - Project bootstrap

Status: Completed

Completed tasks:

- [x] Initialize backend project structure
- [x] Add dependency management
- [x] Configure environment-based settings
- [x] Configure database session management
- [x] Configure Redis and Celery
- [x] Add health check endpoints
- [x] Add base exception handling and response envelopes
- [x] Add structured logging
- [x] Add Docker Compose for local dev
- [x] Add `.env.example`

Validation notes:

- FastAPI app skeleton is available and OpenAPI docs route is enabled.
- Redis, database, and worker wiring exist in code and Docker Compose.
- Baseline Alembic configuration exists.

## Phase 1 - Tenancy, auth, RBAC, audit

Status: Completed

Completed tasks:

- [x] Create models and migrations for tenant structure
- [x] Create user, role, permission, membership models
- [x] Implement login, refresh, logout
- [x] Add request-scoped authenticated user context
- [x] Add tenant scope resolution dependency
- [x] Add RBAC/permission checks
- [x] Add audit log recording hooks (auth-focused foundation)
- [x] Add staff creation and membership APIs

Notes:

- Password reset and account activation are not implemented yet and should be included in a later auth hardening pass.

## Phase 2 - Admin masters and configuration

Status: Completed

Tasks:

- [x] Build CRUD APIs for admin masters (create + list for v1 baseline)
- [x] Add validation for uniqueness per tenant/facility
- [x] Add tenant settings API
- [x] Add numbering/prefix config (invoice and MRN prefix in tenant settings)
- [x] Add doctor schedule base models

Validation notes:

- New migration `20260413_0002` includes masters and schedule tables.
- Route groups added for wards/rooms/beds, catalog services, medicines, lab tests, and doctor schedules.

## Phase 3 - Patient management

Status: Completed

Tasks:

- [x] Create patient and patient document models
- [x] Add registration API
- [x] Add search and filter endpoints
- [x] Add duplicate warning logic
- [x] Add patient profile/timeline aggregation API

Validation notes:

- New migration `20260414_0003` adds `patients` and `patient_documents`.
- Patient module routes include register, update, search, and timeline endpoints.

## Phase 4 - Appointment and scheduling

Status: Completed

Tasks:

- [x] Implement doctor schedule availability logic
- [x] Build appointment booking API
- [x] Add reschedule and cancel rules
- [x] Add arrival and queue status updates
- [x] Add daily calendar/list views
- [x] Add reminder-job creation hooks

Validation notes:

- New migration `20260414_0004` adds `appointments` and `appointment_history`.
- Appointment status transitions are validated server-side.
- Reminder job hook is wired through Celery task `tasks.notifications.send_appointment_reminder`.

## Phase 5 - Encounters and prescriptions

Status: Completed

Tasks:

- [x] Implement encounter models and schemas
- [x] Build encounter create/update flows
- [x] Add prescription models
- [x] Add lab order trigger from encounter
- [x] Add printable encounter outputs

Validation notes:

- New migration `20260414_0005` adds encounters, vitals, prescriptions, and encounter lab order tables.
- Encounter APIs support OPD-style data capture with vitals, diagnosis, prescription, and follow-up.

## Phase 6 - Admissions and bed management

Status: Completed

Tasks:

- [x] Create admission and bed assignment workflow models
- [x] Implement admit and transfer workflows
- [x] Add occupancy checks and current admissions view
- [x] Implement discharge summary and discharge closure

Validation notes:

- New migration `20260414_0006` adds admissions, bed assignments, and discharge summaries.
- Bed double-allocation is blocked by active assignment checks.

## Phase 7 - Billing workflow

Status: Completed

Tasks:

- [x] Create billing workflow entities (invoice, line item, payment, refund, receipt)
- [x] Implement draft/pending invoice creation logic
- [x] Add payment and refund endpoints
- [x] Add receipt generation
- [x] Add invoice listing for due/pending tracking

Validation notes:

- New migration `20260414_0007` adds billing workflow tables.
- Invoice status and due amount are recalculated after payments/refunds.

## Phase 8 - Pharmacy workflow

Status: Completed

Tasks:

- [x] Add stock movement and dispensing entities
- [x] Build stock-in API
- [x] Implement dispense flow linked to stock checks
- [x] Add low-stock alert endpoint

Validation notes:

- New migration `20260414_0008` adds stock movements and dispense records/items.
- Negative stock is blocked during dispense validation.

## Phase 9 - Lab workflow

Status: Completed

Tasks:

- [x] Add lab order, lab order item, result, and report entities
- [x] Build lab order creation and status update endpoints
- [x] Add result entry and report upload APIs

Validation notes:

- New migration `20260414_0009` adds lab workflow tables.
- Lab order state transitions and timestamps are captured.

## Phase 10 - WhatsApp notifications

Status: Completed

Tasks:

- [x] Build provider abstraction and adapters
- [x] Add template models and APIs
- [x] Add send logging and attempt tracking
- [x] Add communication preference checks

Validation notes:

- New migration `20260414_0010` adds notification and preference tables.
- Notification send path records logs/attempts and respects patient opt-out.

## Phase 11 - Reporting and hardening

Status: Completed

Tasks:

- [x] Add dashboard and operational report endpoints
- [x] Add occupancy and low-stock reports
- [x] Add hardening indexes for key status queries

Validation notes:

- New migration `20260414_0011` adds indexes for invoice/lab/admission statuses.
- Report endpoints are available under `/api/v1/reports/*`.

## Post-phase API contract hardening

Status: Completed

Tasks:

- [x] Added shared status enums (`appointments`, `encounters`, `admissions`, `invoices`, `lab`, `notifications`)
- [x] Added centralized error code catalog in `app/common/error_codes.py`
- [x] Added shared list query/pagination utilities
- [x] Updated key list endpoints to return pagination metadata
- [x] Aligned key appointment and billing error/transition handling to shared contracts

Validation notes:

- No linter errors after contract updates.
- Shared contracts are now reusable across existing and future modules.

## Final pagination consistency pass

Status: Completed

Tasks:

- [x] Standardized tenancy list endpoints with shared pagination metadata
- [x] Standardized admissions list endpoints with shared pagination metadata
- [x] Standardized pharmacy list/report endpoints with shared pagination metadata
- [x] Standardized lab list endpoints with shared pagination metadata
- [x] Standardized reports low-stock list endpoint with shared pagination metadata

Validation notes:

- All updated endpoints now support `page` and `page_size` query params.
- No linter errors after consistency updates.

## Final list query contract pass

Status: Completed

Tasks:

- [x] Added `search` query support to remaining list endpoints
- [x] Added `sort_by` and `sort_order` support to remaining list endpoints
- [x] Kept pagination contract (`page`, `page_size`) aligned with search/sort contract

Validation notes:

- List endpoints now consistently expose: `search`, `sort_by`, `sort_order`, `page`, `page_size`.
- No linter errors after list contract alignment.

## Release-readiness sweep

Status: Completed

Tasks:

- [x] Audited app-wide `AppException` usage for obvious contract inconsistencies
- [x] Replaced high-impact literal error codes with shared `ErrorCodes` constants
- [x] Aligned additional status literals to shared enums in lab/notification/admission flows
- [x] Re-ran diagnostics after cleanup

Validation notes:

- No linter errors after release-readiness sweep.
- Error and status handling now uses shared contracts more consistently across core workflows.
