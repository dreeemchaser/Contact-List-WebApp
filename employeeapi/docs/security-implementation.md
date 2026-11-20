# Security implementation reference

This page describes the security implementation shipped on `master`. For endpoint access rules and operational guidance, see [security.md](security.md); for the complete route inventory, see [api-contract.md](../../docs/api-contract.md).

## Authentication

- Accounts are `Employee` records. Users sign in with email and password; passwords use BCrypt.
- `POST /auth/login` returns a short-lived JWT access token and an opaque refresh token. Refresh tokens are stored hashed, rotated on refresh, and revocable on logout.
- `JwtAuthFilter` validates access tokens and places the employee principal in Spring Security's context. Sessions are stateless.
- Password reset uses expiring, single-use tokens. Repeated failed logins trigger a configurable temporary account lock.
- There is no `User` table and no `/auth/register` endpoint. HR/Admin employee creation provisions accounts.

## Authorization

`SecurityConfig` defines URL and role rules. Services and controllers also enforce record ownership and organizational scope where applicable; URL authorization alone does not describe all data-level checks. In particular, employee self-service routes, manager team views, leave calendar visibility, and document downloads apply scope checks in application code.

The `/auth/**` matcher permits requests through the URL authorization layer so login, refresh, logout, and password recovery work without a session. Profile and password-change operations still require the authenticated principal in the controller.

## Relevant code

| Concern | Implementation |
|---|---|
| URL authorization and stateless sessions | `security/SecurityConfig.java` |
| Access token filter and principal creation | `security/JwtAuthFilter.java` |
| Token generation and validation | `security/JwtUtil.java` |
| Employee principal lookup | `security/UserDetailsServiceImpl.java` |
| Password hashing | `SecurityConfig.passwordEncoder()` (BCrypt) |
| Refresh-token persistence and rotation | `RefreshToken`, `RefreshTokenService` |
| Failed-login lockout | `LoginAttemptService` and employee lock fields |
| Password reset | `PasswordResetToken` and password-reset services |
| CORS | `config/Config.java` |

## Configuration notes

The access-token secret and lifetime, refresh-token lifetime, account lockout, password-reset lifetime, mail delivery, and allowed CORS origins are configured in `application.yml` and can be overridden with environment variables. Keep production secrets outside source control. Outbound email is disabled unless explicitly configured.

The CORS filter currently allows GET, POST, PUT, PATCH, DELETE, and OPTIONS. See `Config.java` for the configured origin and header lists.
