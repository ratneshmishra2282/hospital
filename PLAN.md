# `HOSPITAL_BACKEND_IMPLEMENTATION_PLAN.md`

## Summary
This document is a build-ready implementation plan for a **multi-tenant hospital management SaaS backend** using **Python, FastAPI, PostgreSQL, Redis, and background workers**. It is written so another agent or engineer can use it directly to implement the project in phases without needing to invent missing architecture decisions.

The product target for v1 is:
- SaaS for **multiple hospitals**
- Each hospital can have **multiple facilities/branches**
- Each facility can have **multiple departments**
- Backend is for **internal staff only** in v1
- **WhatsApp integration is required**
- **Basic billing, pharmacy, and lab flows are in scope**

---

## Product Goals
The backend must support these core business outcomes:

- Onboard multiple hospital customers into one platform
- Let each hospital manage departments, staff, patients, appointments, visits, admissions, billing, pharmacy, and lab operations
- Enforce strict tenant isolation across all data and APIs
- Support operational notifications through WhatsApp
- Provide a stable, documented REST API for the existing frontend UI
- Be production-ready enough to scale after v1 without a rewrite

Success criteria:
- A tenant admin can configure a hospital and invite staff
- Reception can register patients and book appointments
- Doctors can manage encounters, prescriptions, and follow-ups
- Staff can admit and discharge patients
- Billing can create invoices and record payments
- Pharmacy can maintain stock and dispense medicines
- Lab can manage tests and publish results
- WhatsApp reminders and operational notifications work asynchronously
- All actions remain tenant-safe and auditable

---

## Chosen Architecture
### Backend style
Use a **modular monolith** first.

Reason:
- Faster to build than microservices
- Easier transaction handling across clinical and billing workflows
- Simpler deployment and debugging for v1
- Still keeps clean module boundaries for future extraction

### Recommended stack
- **API Framework:** FastAPI
- **Language:** Python 3.12+
- **Database:** PostgreSQL
- **ORM:** SQLAlchemy 2.x
- **Migrations:** Alembic
- **Validation / Schemas:** Pydantic v2
- **Cache / queue broker:** Redis
- **Async jobs:** Celery
- **Auth:** JWT access + refresh tokens
- **File storage:** S3-compatible object storage
- **Testing:** Pytest
- **Containerization:** Docker + Docker Compose
- **Reverse proxy:** Nginx or managed ingress
- **Observability:** structured logs + metrics + health endpoints

### High-level system components
1. FastAPI application
2. PostgreSQL database
3. Redis instance
4. Celery worker
5. Celery beat or scheduler for reminders
6. S3-compatible storage for generated documents and uploads
7. WhatsApp provider integration layer
8. Admin/dev tooling for migrations, seeding, and docs

---

## Multi-Tenant Domain Model
Use this hierarchy:

- **Platform**
- **Tenant**: hospital customer account
- **Facility**: branch/hospital under a tenant
- **Department**: unit inside a facility
- **UserMembership**: user mapped to tenant/facility/department with role

### Tenancy rules
- Every business record must include `tenant_id`
- Records that belong to a branch/hospital must also include `facility_id`
- Records that are department-specific should also include `department_id`
- Tenant context must come from authenticated identity, not from raw client input alone
- All queries must be tenant-filtered by default in the repository/service layer
- Cross-tenant access must be impossible through API paths, IDs, or joins

### v1 tenancy decision
Use **one shared PostgreSQL database** with strict row isolation, not separate databases per tenant.

Reason:
- Faster onboarding
- Easier migrations and operations
- Lower cost
- Good enough for v1 if isolation is enforced consistently

---

## Core Modules
The codebase should be organized into these modules:

- `app/core`
- `app/common`
- `app/modules/auth`
- `app/modules/tenancy`
- `app/modules/users`
- `app/modules/patients`
- `app/modules/appointments`
- `app/modules/encounters`
- `app/modules/admissions`
- `app/modules/billing`
- `app/modules/pharmacy`
- `app/modules/lab`
- `app/modules/notifications`
- `app/modules/reports`
- `app/modules/audit`

### Suggested folder layout
```text
app/
  api/
    deps.py
    router.py
  core/
    config.py
    security.py
    database.py
    redis.py
    logging.py
    exceptions.py
  common/
    enums.py
    pagination.py
    responses.py
    mixins.py
  modules/
    auth/
      models.py
      schemas.py
      service.py
      repository.py
      router.py
    tenancy/
    users/
    patients/
    appointments/
    encounters/
    admissions/
    billing/
    pharmacy/
    lab/
    notifications/
    reports/
    audit/
  workers/
    celery_app.py
    tasks/
  tests/
  main.py
alembic/
docker/
```

---

## Must-Have Functional Features
## 1. Identity, Authentication, and Access Control
### Required features
- User login
- Refresh token flow
- Logout
- Password reset
- Account activation
- Role-based access control
- Permission-based capability checks
- Session/token invalidation
- Login audit log

### Required v1 roles
- `super_admin`
- `tenant_admin`
- `facility_admin`
- `doctor`
- `nurse`
- `receptionist`
- `lab_technician`
- `pharmacist`
- `billing_staff`

### Required permission groups
- patient management
- appointment management
- encounter management
- admission management
- invoice/payment management
- pharmacy stock/dispense
- lab order/result management
- user/role management
- report access
- settings/config access
- audit view access

### Implementation notes
- Keep roles as named bundles of permissions
- Check permissions in service/dependency layer, not only in frontend
- Support staff limited to one or more facilities/departments

---

## 2. Tenant and Admin Setup
### Required features
- Create tenant
- Create facilities for a tenant
- Create departments under a facility
- Create staff users
- Assign roles and memberships
- Configure tenant settings
- Configure branding metadata
- Configure numbering rules
- Configure WhatsApp templates/providers
- Configure service catalog, wards, rooms, beds, lab tests, medicines

### Tenant settings should include
- tenant name
- logo URL
- timezone
- currency
- invoice prefix
- MRN prefix
- WhatsApp configuration reference
- reminder timings
- enabled feature flags

---

## 3. Patient Management
### Required features
- Register patient
- Edit patient profile
- Search patient by MRN, phone, name
- Manage demographic details
- Manage emergency contact
- Record allergies and chronic conditions
- Upload patient documents
- Duplicate-detection warnings
- View patient timeline

### Patient timeline should include
- appointments
- encounters
- admissions
- prescriptions
- lab orders/results
- invoices/payments

### Required patient fields
- patient ID / UUID
- MRN
- full name
- DOB or age
- gender
- phone
- alternate phone
- address
- emergency contact
- blood group
- allergies
- chronic conditions
- consent flags
- status

---

## 4. Appointment and Scheduling
### Required features
- Doctor schedule management
- Department availability
- Book appointment
- Reschedule appointment
- Cancel appointment
- Confirm appointment
- Walk-in creation
- Token/queue handling
- Mark patient arrival
- Mark no-show
- Daily appointment list views

### Required statuses
- `scheduled`
- `confirmed`
- `arrived`
- `in_consultation`
- `completed`
- `cancelled`
- `no_show`

### Rules
- Prevent booking outside availability
- Prevent invalid schedule overlaps
- Keep full history of reschedules/cancellations
- Reminder jobs must be async

---

## 5. Encounter / OPD Management
### Required features
- Create encounter from appointment
- Create encounter for walk-in
- Record vitals
- Record chief complaint
- Record clinical notes
- Record diagnosis
- Create prescription
- Order lab tests
- Add follow-up date
- Close encounter

### Encounter output should support
- printable summary
- prescription generation
- follow-up instruction output

### v1 diagnosis decision
- Diagnosis text is mandatory
- ICD mapping is optional and can be added later

---

## 6. Admission / IPD Basics
### Required features
- Admit patient
- Assign ward/room/bed
- Transfer patient between beds or wards
- Track occupancy
- Track attending doctor and department
- Create discharge record
- Create discharge summary
- Mark discharge status

### Required statuses
- `admitted`
- `transferred`
- `discharged`
- `cancelled`

### Rules
- One active bed assignment per admission
- Prevent double-allocation of beds
- Preserve admission transfer history

---

## 7. Billing
### Required features
- Service catalog
- Consultation charges
- Procedure charges
- Bed charges
- Lab charges
- Pharmacy charges
- Invoice generation
- Payment recording
- Partial payments
- Refunds
- Receipts
- Due calculation
- Daily cashier summary
- Revenue summary

### Required statuses
- `draft`
- `pending`
- `partially_paid`
- `paid`
- `cancelled`
- `refunded`

### v1 billing scope
Include:
- self-pay billing
- manual payment recording
- receipt generation

Exclude from v1 unless specifically needed:
- insurance claims
- pre-authorizations
- advanced accounting ledger
- GST/tax edge cases beyond configurable invoice totals

---

## 8. Pharmacy Basics
### Required features
- Medicine master
- Batch tracking
- Expiry tracking
- Stock in
- Stock out
- Reorder threshold
- Prescription-linked dispensing
- Low-stock alerts
- Near-expiry alerts

### Rules
- Dispense must validate stock availability
- Prefer FIFO by expiry/batch unless explicit override is allowed
- Stock movements must be auditable
- Negative stock must be blocked

---

## 9. Lab Basics
### Required features
- Lab test catalog
- Lab order creation
- Sample collection status
- Processing status
- Result entry
- Report generation/upload
- Report-ready notification

### Required statuses
- `ordered`
- `collected`
- `processing`
- `completed`
- `cancelled`

---

## 10. WhatsApp Integration
### Required features
- Provider abstraction layer
- Template management
- Notification event mapping
- Async sending
- Delivery logging
- Retry handling
- Failure reason tracking
- Consent-aware sending

### Required v1 use cases
- appointment confirmation
- appointment reminder
- cancellation/reschedule notification
- invoice/payment confirmation
- lab report ready notification
- discharge-related notification if needed operationally

### Implementation decision
Create an abstraction like:
- `WhatsAppProvider`
- `MetaWhatsAppProvider`
- `TwilioWhatsAppProvider`

The app should call the abstraction, never the provider SDK directly from business modules.

---

## 11. Reporting and Dashboard
### Required v1 dashboards
- today’s appointments
- current admissions
- today’s discharges
- pending payments
- revenue summary
- low stock medicines
- bed occupancy

### Required exports
- CSV export for list/report endpoints
- PDF generation for invoice, receipt, prescription, lab report, discharge summary

---

## Non-Functional Requirements
### Security
- JWT auth with short-lived access tokens
- Refresh token rotation
- Password hashing with `bcrypt` or `argon2`
- Rate limiting on auth endpoints
- Sensitive data logging restrictions
- Audit logs for all sensitive state changes
- Role and permission enforcement server-side

### Performance
- Use indexes for patient search, appointment filtering, invoice lookups, stock queries
- Paginate all list APIs
- Avoid N+1 query patterns
- Cache low-risk reference/master data where useful
- Use async jobs for reminders and document generation

### Reliability
- Retry WhatsApp jobs
- Dead-letter failed notification jobs
- Expose health/readiness endpoints
- Separate synchronous request handling from long-running tasks

### Observability
- structured logs with request ID
- tenant ID in logs
- error correlation IDs
- endpoint-level metrics
- worker health metrics

---

## API Design
Use versioned REST under `/api/v1`.

## Top-level route groups
- `/auth`
- `/tenants`
- `/facilities`
- `/departments`
- `/users`
- `/roles`
- `/patients`
- `/appointments`
- `/encounters`
- `/admissions`
- `/wards`
- `/beds`
- `/catalog/services`
- `/invoices`
- `/payments`
- `/pharmacy/medicines`
- `/pharmacy/stock`
- `/pharmacy/dispense`
- `/lab/tests`
- `/lab/orders`
- `/lab/results`
- `/notifications/whatsapp`
- `/templates`
- `/reports`
- `/audit-logs`

## API response conventions
- Standard paginated list response
- Standard error envelope with code/message/details
- Consistent timestamp format in UTC
- Soft delete for configuration/master data only
- Business records should be cancelled/inactivated, not deleted

## Example shared response pattern
```json
{
  "data": {},
  "meta": {
    "request_id": "uuid",
    "pagination": null
  },
  "error": null
}
```

## Example error pattern
```json
{
  "data": null,
  "meta": {
    "request_id": "uuid"
  },
  "error": {
    "code": "APPOINTMENT_SLOT_UNAVAILABLE",
    "message": "The selected appointment slot is no longer available.",
    "details": {}
  }
}
```

---

## Core Data Entities
These are the minimum entities to model early.

### Platform / IAM
- Tenant
- TenantSettings
- Facility
- Department
- User
- Role
- Permission
- UserMembership
- RefreshToken
- AuditLog

### Clinical / operations
- Patient
- PatientDocument
- Appointment
- DoctorSchedule
- Encounter
- EncounterVital
- Diagnosis
- Prescription
- PrescriptionItem
- Admission
- Bed
- Ward
- BedAssignment
- DischargeSummary

### Billing
- ServiceCatalogItem
- Invoice
- InvoiceLineItem
- Payment
- Refund
- Receipt

### Pharmacy
- Medicine
- MedicineBatch
- StockMovement
- DispenseRecord
- DispenseItem

### Lab
- LabTest
- LabOrder
- LabOrderItem
- LabResult
- LabReportFile

### Notifications
- NotificationTemplate
- NotificationLog
- NotificationAttempt
- PatientCommunicationPreference

---

## Cross-Cutting Technical Decisions
### Database
- Use UUID primary keys
- Add `created_at`, `updated_at`, `created_by`, `updated_by`
- Add `tenant_id` to all business tables
- Add optimistic concurrency or guarded updates for:
  - payments
  - stock deduction
  - bed assignment
  - invoice settlement

### Files
Use object storage for:
- prescriptions
- invoice PDFs
- receipts
- discharge summaries
- lab reports
- uploaded attachments

### Background jobs
Use Celery for:
- WhatsApp sends
- scheduled reminders
- PDF generation
- report export jobs
- low-stock alert jobs

---

## Implementation Sequence
## Phase 0: Project bootstrap
### Deliverables
- FastAPI app skeleton
- Docker setup
- Postgres and Redis services
- Alembic configured
- Celery configured
- Base config/settings
- Logging and error handling
- OpenAPI enabled
- CI basics for lint + tests

### Tasks
1. Initialize backend project structure
2. Add dependency management
3. Configure environment-based settings
4. Configure database session management
5. Configure Redis and Celery
6. Add health check endpoints
7. Add base exception handling and response envelopes
8. Add structured logging
9. Add Docker Compose for local dev
10. Add `.env.example`

### Acceptance criteria
- App boots locally
- Database connects
- Redis connects
- Worker starts
- Alembic migration runs
- OpenAPI docs render successfully

---

## Phase 1: Tenancy, auth, RBAC, audit
### Deliverables
- tenant/facility/department models
- user and membership models
- auth endpoints
- role and permission enforcement
- audit logging foundation

### Tasks
1. Create models and migrations for tenant structure
2. Create user, role, permission, membership models
3. Implement login, refresh, logout
4. Implement password reset flow
5. Add request-scoped authenticated user context
6. Add tenant scope resolution dependency
7. Add RBAC/permission checks
8. Add audit log recording hooks
9. Add staff creation and membership APIs

### Acceptance criteria
- Staff can log in
- Tenant admins can manage users in their own tenant only
- Permission checks block unauthorized actions
- All auth-sensitive events are audited

---

## Phase 2: Admin masters and configuration
### Deliverables
- facility/department management
- wards, rooms, beds
- service catalog
- medicine master
- lab test catalog
- tenant settings

### Tasks
1. Build CRUD APIs for admin masters
2. Add validation for uniqueness per tenant/facility
3. Add tenant settings API
4. Add numbering/prefix config
5. Add doctor schedule base models

### Acceptance criteria
- Tenant admin can fully configure a new hospital account
- Master data is isolated per tenant
- Frontend can fetch all setup data needed for workflows

---

## Phase 3: Patient management
### Deliverables
- patient registration
- patient update
- patient search
- duplicate detection
- patient timeline

### Tasks
1. Create patient and patient document models
2. Add registration API
3. Add search and filter endpoints
4. Add duplicate warning logic
5. Add patient profile/timeline aggregation API

### Acceptance criteria
- Reception can register and search patients quickly
- Duplicate warnings appear for likely matches
- Timeline aggregates operational history correctly

---

## Phase 4: Appointment and scheduling
### Deliverables
- doctor schedules
- appointments
- queue/token management
- reschedule/cancel/confirm flows

### Tasks
1. Implement doctor schedule availability logic
2. Build appointment booking API
3. Add reschedule and cancel rules
4. Add arrival and queue status updates
5. Add daily calendar/list views
6. Add reminder-job creation hooks

### Acceptance criteria
- Booking respects availability
- Double-booking is blocked
- Appointment state transitions are valid
- Reminder jobs are generated asynchronously

---

## Phase 5: Encounters and prescriptions
### Deliverables
- encounter creation
- vitals
- diagnosis
- notes
- prescription
- lab order generation
- follow-up capture

### Tasks
1. Implement encounter models and schemas
2. Build encounter create/update flows
3. Add prescription models
4. Add lab order trigger from encounter
5. Add printable encounter outputs

### Acceptance criteria
- Doctor can complete an OPD consultation end-to-end
- Prescription and lab order are linked to encounter
- Patient timeline shows encounter results

---

## Phase 6: Admissions and bed management
### Deliverables
- admit patient
- assign bed
- transfer
- discharge
- occupancy tracking

### Tasks
1. Create admission, ward, bed, assignment models
2. Implement admit and transfer workflows
3. Add occupancy checks
4. Implement discharge summary and discharge closure

### Acceptance criteria
- Bed double-booking is blocked
- Transfer history is preserved
- Current occupancy is queryable accurately

---

## Phase 7: Billing
### Deliverables
- invoice creation
- service line items
- payment recording
- receipts
- dues

### Tasks
1. Create catalog and billing entities
2. Implement draft and final invoice logic
3. Add payment and refund endpoints
4. Add receipt generation
5. Add cashier summary and outstanding reports

### Acceptance criteria
- Billing staff can create and settle invoices
- Partial payment logic works correctly
- Invoice totals remain consistent under updates

---

## Phase 8: Pharmacy
### Deliverables
- stock management
- batch tracking
- dispense flow

### Tasks
1. Create medicine, batch, stock movement models
2. Build stock-in and stock-adjustment APIs
3. Implement dispense flow linked to prescription
4. Add low-stock and expiry query/report endpoints

### Acceptance criteria
- Negative stock is blocked
- Dispense reduces valid stock correctly
- Audit log captures stock mutations

---

## Phase 9: Lab
### Deliverables
- lab orders
- sample tracking
- result entry
- report publication

### Tasks
1. Create lab entities
2. Build order and processing endpoints
3. Add result entry and report upload/generation
4. Add report-ready notification trigger

### Acceptance criteria
- Lab technician can move an order through all valid states
- Reports are attached and retrievable
- Notifications can be triggered after completion

---

## Phase 10: WhatsApp notifications
### Deliverables
- provider abstraction
- templates
- send jobs
- delivery tracking
- reminder scheduler

### Tasks
1. Build provider interface
2. Implement first provider adapter
3. Add notification template models
4. Add notification event service
5. Add Celery tasks for async send
6. Add retries and failure logging
7. Add reminder scheduling
8. Add communication preference checks

### Acceptance criteria
- Appointment reminders send successfully
- Delivery attempts are logged
- Failures are visible for operational follow-up

---

## Phase 11: Reporting and hardening
### Deliverables
- dashboards
- exports
- operational reports
- production-readiness improvements

### Tasks
1. Build dashboard aggregate endpoints
2. Add CSV/PDF export flows
3. Add low-stock, occupancy, dues reports
4. Add metrics and request tracing
5. Add rate limiting
6. Add performance tuning and indexing review
7. Add backup and restore runbook
8. Add deployment checklist

### Acceptance criteria
- All major dashboards load within acceptable latency
- Exports work reliably
- Health checks, logs, and worker monitoring are in place

---

## Public Interfaces / Contracts That Must Be Fixed Early
These decisions should be locked before frontend/backend integration expands.

### 1. Auth contract
- login payload
- refresh payload
- token response shape
- `me` endpoint response

### 2. Shared list/query pattern
- pagination params
- sorting params
- search params
- filter behavior

### 3. Status enums
Freeze status names for:
- appointments
- encounters
- admissions
- invoices
- lab orders
- notifications

### 4. ID strategy
- UUID everywhere for API resources
- human-readable numbers only as display/business identifiers

### 5. Error code catalog
Create stable error codes for:
- auth failures
- permission failures
- invalid workflow transition
- stock unavailable
- bed unavailable
- duplicate patient warning
- invoice/payment state conflicts

---

## Testing Plan
## Unit tests
- auth token creation/refresh
- permission checks
- tenant scoping
- patient duplicate matching
- appointment availability logic
- encounter workflow rules
- billing total calculation
- payment application
- stock deduction
- bed assignment locking
- notification event mapping

## Integration tests
- login and access control
- tenant admin creates staff
- patient registration and search
- appointment book/reschedule/cancel
- encounter with prescription and lab order
- admission and discharge
- invoice creation and payment
- pharmacy stock-in and dispense
- lab order to result completion
- WhatsApp log creation and retry behavior

## Security tests
- cross-tenant access attempt fails
- role without permission is blocked
- invalid token is rejected
- expired refresh token is rejected
- soft-deleted master data cannot be used incorrectly

## Performance tests
- patient search at scale
- appointment listing for busy facilities
- dashboard aggregate queries
- invoice listing by status
- low-stock queries

## UAT scenarios
- receptionist flow
- doctor consultation flow
- nurse admission support flow
- pharmacist dispense flow
- lab technician result flow
- billing clerk payment flow
- tenant admin setup flow

---

## DevOps / Environment Plan
### Environments
- local
- staging
- production

### Environment variables
Define at minimum:
- app name/environment
- database URL
- redis URL
- JWT secret and expiry settings
- storage bucket settings
- WhatsApp provider credentials
- email/password-reset settings if used
- CORS origins
- logging level

### Deployment notes
- Use one API deployment and one worker deployment
- Run migrations as part of controlled release workflow
- Keep scheduled reminder jobs in worker scheduler
- Store uploaded/generated files outside app containers

---

## Definition of Done for v1
The backend is considered v1-ready when all of the following are true:

- Multi-tenant isolation is implemented and tested
- RBAC is enforced across all modules
- Tenant admin setup is complete
- Patient registration/search works
- Appointment booking and reminder flow works
- Encounter and prescription flow works
- Admission and discharge flow works
- Billing works for core self-pay workflows
- Pharmacy stock and dispensing works
- Lab ordering and reporting works
- WhatsApp notifications work through one provider
- Audit logs exist for sensitive operations
- OpenAPI documentation is complete
- Automated tests cover critical workflows
- Staging deployment is functional end-to-end

---

## Assumptions and Defaults
- The frontend UI already exists and will integrate against REST APIs
- v1 supports internal staff only, not patient self-service login
- One tenant may have multiple facilities and departments
- Shared database multi-tenancy is acceptable for v1
- Basic billing/pharmacy/lab are mandatory
- WhatsApp is mandatory
- Insurance claims, HR, payroll, and deep accounting are out of scope for v1
- Modular monolith is the correct architecture for initial delivery
- FastAPI is the required Python backend framework target

---

## Suggested Build Order for Another Agent
If another agent is asked to implement this project, use this exact order:

1. Bootstrap project skeleton, DB, Redis, Celery, config, docs
2. Implement tenancy, auth, RBAC, audit
3. Implement hospital setup masters and settings
4. Implement patient module
5. Implement appointments and scheduling
6. Implement encounters and prescriptions
7. Implement admissions and bed management
8. Implement billing
9. Implement pharmacy
10. Implement lab
11. Implement WhatsApp notifications
12. Implement dashboards, exports, and hardening
13. Run integration/UAT/performance checks
14. Prepare staging deployment and seed data

