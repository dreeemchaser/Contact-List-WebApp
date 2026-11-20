# EmployeeHub API Reference

This route inventory describes the API implemented on `master`. It is based on
the live Spring controllers and `SecurityConfig`; it replaces the older
aspirational contract. Swagger at [`/swagger-ui/index.html`](http://localhost:8080/swagger-ui/index.html)
shows the generated request and response schemas. The backend reference is
[employeeapi/docs/api.md](../employeeapi/docs/api.md).

## Conventions

- Base URL: `http://localhost:8080`; routes have no version prefix.
- Protected endpoints use `Authorization: Bearer <accessToken>`.
- Most JSON endpoints wrap results in `ApiResponse<T>` (`success`, `message`,
  and `data`). Health and file-download responses are exceptions.
- `ALL` means any authenticated role. The service also enforces ownership and
  manager scope where noted; route access alone does not grant access to every
  employee's data.
- List endpoints that accept Spring `Pageable` use `page`, `size`, and `sort`.

## Authentication

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/auth/login` | Public | Login by email and password; returns access and refresh tokens. Repeated failures can return 423 with `Retry-After`. |
| POST | `/auth/refresh` | Public | Rotate a refresh token and return a new token pair. |
| POST | `/auth/logout` | Public | Revoke the submitted refresh token. |
| POST | `/auth/forgot-password` | Public | Request a password-reset email; response does not reveal whether the email exists. |
| POST | `/auth/reset-password` | Public | Reset password with a valid single-use token. |
| GET | `/auth/me` | Authenticated principal required | Read the caller's profile. |
| PATCH | `/auth/me` | Authenticated principal required | Update the caller's profile. |
| POST | `/auth/change-password` | Authenticated principal required | Change the caller's password. |

There is no registration endpoint. HR/Admin creates accounts through
`POST /employees`; seed accounts are also created on first boot.

## Employees and organisation

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/employees` | Authenticated; results are role-scoped | Paginated employee list; optional `departmentId`, `teamId`, and `status` filters. |
| GET | `/employees/{id}` | Authenticated; service checks visibility | Read an employee profile. |
| POST | `/employees` | HR_ADMIN, SUPER_ADMIN | Create an employee. |
| PUT | `/employees/{id}` | HR_ADMIN, SUPER_ADMIN | Update an employee. |
| DELETE | `/employees/{id}` | HR_ADMIN, SUPER_ADMIN | Delete an employee. |
| PATCH | `/employees/{id}/status` | HR_ADMIN, SUPER_ADMIN | Change employment status. |
| POST | `/employees/{id}/offboard` | HR_ADMIN, SUPER_ADMIN | Terminate employee, cancel pending leave, deactivate active benefits, notify manager, and audit the action. |
| POST | `/employees/{id}/photo` | HR_ADMIN, SUPER_ADMIN | Upload an employee photo. |
| GET | `/employees/photo/{filename}` | Public | Retrieve an employee photo. |
| GET | `/departments` | Authenticated | List departments. |
| POST | `/departments` | HR_ADMIN, SUPER_ADMIN | Create a department. |
| PUT | `/departments/{id}` | HR_ADMIN, SUPER_ADMIN | Update a department. |
| DELETE | `/departments/{id}` | HR_ADMIN, SUPER_ADMIN | Delete a department. |
| GET | `/teams` | Authenticated | List teams; optional `departmentId` filter. |
| POST | `/teams?departmentId={id}` | HR_ADMIN, SUPER_ADMIN | Create a team under a department. |
| PUT | `/teams/{id}` | HR_ADMIN, SUPER_ADMIN | Update a team. |
| DELETE | `/teams/{id}` | HR_ADMIN, SUPER_ADMIN | Delete a team. |

## Leave and timesheets

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/leave/requests` | MANAGER, HR_ADMIN, SUPER_ADMIN | List leave requests; managers see their direct reports. |
| GET | `/leave/requests/my` | Authenticated | List the caller's leave requests. |
| POST | `/leave/requests` | Authenticated | Submit leave; sick leave longer than three working days requires `documentationConfirmed`. |
| PATCH | `/leave/requests/{id}/approve` | MANAGER, HR_ADMIN, SUPER_ADMIN | Approve a pending request; managers can approve only direct reports. |
| PATCH | `/leave/requests/{id}/reject` | MANAGER, HR_ADMIN, SUPER_ADMIN | Reject a pending request. |
| DELETE | `/leave/requests/{id}` | Authenticated | Cancel the caller's pending request. |
| GET | `/leave/balances/my` | Authenticated | Read the caller's leave balances. |
| GET | `/leave/calendar?year={year}&month={month}` | Authenticated | Read approved leave for the requested month, scoped to the caller: own leave for employees, direct reports for managers, all employees for HR/SUPER_ADMIN. Optional `leaveTypeId` filter. |
| GET | `/timesheets/my` | Authenticated | List the caller's timesheets. |
| GET | `/timesheets` | MANAGER, HR_ADMIN, SUPER_ADMIN | List timesheets; manager results are scoped to direct reports. |
| POST | `/timesheets` | Authenticated | Create a draft timesheet for the caller. |
| POST | `/timesheets/{id}/entries` | Authenticated | Add an entry to the caller's draft timesheet. |
| PATCH | `/timesheets/{id}/submit` | Authenticated | Submit the caller's draft timesheet. |
| PATCH | `/timesheets/{id}/approve` | MANAGER, HR_ADMIN, SUPER_ADMIN | Approve a submitted timesheet; manager scope is enforced by the service. |
| PATCH | `/timesheets/{id}/reject` | MANAGER, HR_ADMIN, SUPER_ADMIN | Reject a submitted timesheet. |
| DELETE | `/timesheets/{id}/entries/{entryId}` | Authenticated | Delete an entry from the caller's draft timesheet. |

## Attendance

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/attendance/clock-in` | Authenticated | Start the caller's attendance session. |
| PATCH | `/attendance/clock-out` | Authenticated | Close the caller's open attendance session. |
| GET | `/attendance/my` | Authenticated | Paginated attendance history for the caller. |
| GET | `/attendance` | MANAGER, HR_ADMIN, SUPER_ADMIN | Paginated attendance records; managers are scoped to direct reports. Optional `employeeId`, `from`, and `to` filters. |

## Documents

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/documents/upload` | Authenticated | Multipart upload (`type`, `file`); optional ISO date `expiryDate`. |
| GET | `/documents/my` | Authenticated | List the caller's documents. |
| GET | `/documents` | HR_ADMIN, SUPER_ADMIN | List all documents. |
| GET | `/documents/{id}/download` | Authenticated; owner/admin/payroll-only rules apply | Download a document the caller is allowed to read. |
| PATCH | `/documents/{id}/access-level` | HR_ADMIN, SUPER_ADMIN | Change document visibility. |
| PATCH | `/documents/{id}/verify` | HR_ADMIN, SUPER_ADMIN | Verify a document. |
| PATCH | `/documents/{id}/reject` | HR_ADMIN, SUPER_ADMIN | Reject a document. |

Access levels are `STANDARD`, `CONFIDENTIAL`, and `PAYROLL_ONLY`. Owners and
HR/SUPER_ADMIN can read their documents; PAYROLL_ADMIN can read `PAYROLL_ONLY`
documents. Payslips default to `PAYROLL_ONLY`.

## Salary and tax tables

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/salary/records` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Create a salary record. |
| GET | `/salary/records/{employeeId}` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Read salary history for an employee. |
| POST | `/salary/payslips/generate` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Generate a monthly payslip using configured PAYE and UIF rules. |
| GET | `/salary/payslips/my` | Authenticated | List the caller's payslips. |
| GET | `/salary/payslips/{id}` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN; service checks ownership | Read a payslip. |
| GET | `/salary/increase-requests/my` | Authenticated | List the caller's salary-increase requests. |
| GET | `/salary/increase-requests` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | List salary-increase requests. |
| POST | `/salary/increase-requests` | Authenticated; manager rule enforced by service | Submit a salary-increase request. |
| PATCH | `/salary/increase-requests/{id}/approve` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Approve a salary-increase request. |
| PATCH | `/salary/increase-requests/{id}/reject` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Reject a salary-increase request. |
| GET | `/tax-brackets` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Paginated tax brackets; optional `taxYear` filter. |
| POST | `/tax-brackets` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Create a tax bracket. |
| PUT | `/tax-brackets/{id}` | PAYROLL_ADMIN, HR_ADMIN, SUPER_ADMIN | Update a tax bracket. |

## Benefits, performance, and notifications

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/benefits` | Authenticated | List benefit types. |
| GET | `/benefits/my` | Authenticated | List the caller's active benefits. |
| POST | `/benefits/apply` | Authenticated | Apply for a benefit. |
| PATCH | `/benefits/applications/{id}/approve` | Authenticated; HR/Admin rule enforced by service | Approve a benefit application. |
| PATCH | `/benefits/applications/{id}/reject` | Authenticated; HR/Admin rule enforced by service | Reject a benefit application. |
| POST | `/performance/cycles` | Authenticated; HR/Admin rule enforced by service | Create a performance cycle. |
| GET | `/performance/cycles` | Authenticated | List performance cycles. |
| POST | `/performance/goals` | Authenticated; manager/HR rule enforced by service | Create a goal. |
| GET | `/performance/goals/my` | Authenticated | List the caller's goals. |
| PATCH | `/performance/goals/{id}/status` | Authenticated; ownership/state rules apply | Update a goal's status. |
| POST | `/performance/reviews` | Authenticated; manager rule enforced by service | Submit a performance review. |
| GET | `/performance/reviews/my` | Authenticated | List the caller's reviews. |
| PATCH | `/performance/reviews/{id}/acknowledge` | Authenticated; ownership rule applies | Acknowledge a review. |
| GET | `/notifications/my` | Authenticated | List the caller's notifications. |
| PATCH | `/notifications/{id}/read` | Authenticated | Mark a notification as read. |
| PATCH | `/notifications/read-all` | Authenticated | Mark all caller notifications as read. |
| GET | `/notifications/preferences` | Authenticated | Read the caller's email preferences. |
| PATCH | `/notifications/preferences/{type}` | Authenticated | Set email delivery for a notification type. |

Email delivery is disabled unless `MAIL_ENABLED=true` and SMTP is configured.
Preference controls apply to email delivery; in-app notifications remain
available.

## Dashboards, audit, and health

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/dashboard/stats` | HR_ADMIN, SUPER_ADMIN | Summary counts for employees and pending work. |
| GET | `/dashboard/department-breakdown` | HR_ADMIN, SUPER_ADMIN | Pending leave, timesheet, and document counts by department. |
| GET | `/audit-logs` | HR_ADMIN, SUPER_ADMIN | Paginated audit entries, filterable by entity type, employee, and date range. |
| GET | `/actuator/health` | Public | Spring Boot health endpoint. |
| GET | `/health` | Authenticated | Application health response. |
| GET | `/health/ready` | Authenticated | Application readiness response. |
