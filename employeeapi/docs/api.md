# API Reference

Base URL: `http://localhost:8080`

> Protected endpoints require `Authorization: Bearer <accessToken>`. Login,
> token refresh/revocation, password reset, Swagger, actuator health, and
> employee-photo retrieval are public. `/auth/me` and `/auth/change-password`
> operate on the authenticated principal. See
> [../../docs/api-contract.md](../../docs/api-contract.md) for the current route and access inventory.

## Authentication

> There is no self-service registration endpoint. New accounts are created by HR/admin via `POST /employees`, or seeded on first boot.

### GET/PATCH /auth/me and POST /auth/change-password
These endpoints read or update the authenticated employee's own profile and
password. Supply a valid access token in the `Authorization` header.

### POST /auth/login `[PUBLIC]`
Login and receive an access token plus a refresh token.

**Request Body:**
```json
{
  "email": "jane@example.com",
  "password": "password123"
}
```

**Response (200 OK):** the access token is short-lived (~15 min); the refresh
token is long-lived (~7 days) and rotated on each use.
```json
{
  "success": true,
  "data": {
    "accessToken": "eyJhbGci...",
    "refreshToken": "8xK3...opaque..."
  }
}
```

**Response (423 Locked):** returned when the account is temporarily locked after
too many failed logins. Includes a `Retry-After` header (seconds) and:
```json
{
  "success": false,
  "message": "Account is temporarily locked due to repeated failed login attempts. Try again later.",
  "data": { "retryAfterSeconds": 900 }
}
```

---

### POST /auth/refresh `[PUBLIC]`
Exchange a valid refresh token for a new access + refresh token pair. The
presented refresh token is revoked (rotation). Presenting an already-revoked
token is treated as compromise and revokes all of the user's active sessions.

**Request Body:**
```json
{ "refreshToken": "8xK3...opaque..." }
```

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "accessToken": "eyJhbGci...",
    "refreshToken": "9pL7...newOpaque..."
  }
}
```

**Response (401 Unauthorized):** the refresh token is unknown, expired, or
revoked. The client should route to login.
```json
{ "success": false, "message": "Invalid or expired refresh token" }
```

---

### POST /auth/logout `[PUBLIC]`
Revoke a refresh token (logout). Idempotent — revoking an unknown or
already-revoked token still returns success.

**Request Body:**
```json
{ "refreshToken": "8xK3...opaque..." }
```

**Response (200 OK):**
```json
{ "success": true, "message": "Logged out successfully" }
```

---

### POST /auth/forgot-password `[PUBLIC]`
Request a password reset link. Always returns the same generic message whether or
not the account exists (no account enumeration). When configured, a reset email
is sent to a known address.

**Request Body:**
```json
{ "email": "jane@example.com" }
```

**Response (200 OK):**
```json
{
  "success": true,
  "message": "If an account exists for that email, a password reset link has been sent."
}
```

---

### POST /auth/reset-password `[PUBLIC]`
Set a new password using a valid reset token from the reset email.

**Request Body:**
```json
{ "token": "the-token-from-the-email", "newPassword": "MyNew@Pass1" }
```

**Response (200 OK):** `{ "success": true, "message": "Password has been reset successfully. You can now sign in." }`

**Errors:** `404` unknown token; `400` expired/used token or password shorter than 8 characters.

---

## Employees

### GET /employees
Get all employees (paginated).

**Query Parameters:**
- `page` (optional): Page number, 0-indexed (default: `0`)
- `size` (optional): Page size (default: `10`)

**Response (200 OK):**
```json
{
  "success": true,
  "data": {
    "content": [
    {
      "id": "uuid-string",
      "employeeNumber": "EMP-001",
      "firstName": "Jane",
      "lastName": "Doe",
      "email": "jane@example.com",
      "jobTitle": "Software Engineer",
      "employmentStatus": "ACTIVE",
      "departmentId": 1,
      "department": "Human Resources",
      "teamId": 1,
      "team": "Management",
      "managerId": "uuid-string-or-null",
      "manager": "Alex Smith"
    }
    ],
    "size": 10,
    "number": 0,
    "totalElements": 25,
    "totalPages": 3
  }
}
```

> All employee endpoints return the same safe projection shown in the `GET /employees` example above (an `EmployeeResponse`): flattened `departmentId`/`department`, `teamId`/`team`, `managerId`/`manager`, plus non-sensitive profile fields (`dateOfBirth`, `gender`, `nationality`, `address`). The `password` hash and the SA `idNumber` (PII) are never included.

### GET /employees/{id}
Get a single employee by ID.

**Response (200 OK):** an `EmployeeResponse` (same shape as a `GET /employees` content item)  
**Response (404 Not Found):** Employee not found

### POST /employees
Create a new employee. Requires `HR_ADMIN` or `SUPER_ADMIN` role.

**Response (201 Created):** the created `EmployeeResponse`.

### PUT /employees/{id}
Update an employee. Requires `HR_ADMIN` or `SUPER_ADMIN` role.

**Response (200 OK):** the updated `EmployeeResponse`. Note: because `idNumber` is not returned, it is only overwritten when a non-blank value is supplied — omitting it preserves the stored value.

### POST /employees/{id}/offboard
Offboard an employee. Requires `HR_ADMIN` or `SUPER_ADMIN` role. Distinct from `PATCH /employees/{id}/status`: this is a dedicated action that, in addition to setting `employmentStatus` to `TERMINATED`, cancels any `PENDING` leave requests for the employee, deactivates their `ACTIVE`/`APPROVED` benefit enrollments (setting each enrollment's `endDate` to the employee's last working day), notifies their manager, and records the transition in the audit log. Refuses to run on an employee who is already `TERMINATED`.

**Request Body:**
```json
{
  "reason": "Resignation",
  "lastWorkingDay": "2026-12-31"
}
```
`reason` is required. `lastWorkingDay` is optional and defaults to today; it cannot be in the past.

**Response (200 OK):** the updated `EmployeeResponse`, with `employmentStatus: "TERMINATED"` and `endDate` set.

**Response (400 Bad Request):** `reason` missing/blank, or `lastWorkingDay` is in the past.

**Response (409 Conflict):** employee is already terminated.

### POST /employees/{id}/photo
Upload an employee profile photo.

**Form Parameters (multipart/form-data):**
- `file`: Image file (JPEG, PNG, GIF)

**Response (200 OK):** the updated `EmployeeResponse` (with the new `profilePhoto`).

---

## Error Responses

```json
{
  "success": false,
  "message": "Employee not found"
}
```

**401 Unauthorized** — missing or invalid JWT token  
**403 Forbidden** — authenticated but insufficient role
