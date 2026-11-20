# Tech — EmployeeHub Stack

## Backend — employeeapi

| Concern | Choice |
|---|---|
| Language | Java 21 |
| Framework | Spring Boot 3.5.13 |
| Build | Maven (mvnw wrapper) |
| Database | PostgreSQL 15 (via Spring Data JPA / Hibernate) |
| ORM / schema | Spring Data JPA + Hibernate (`ddl-auto=validate`); Flyway owns schema changes |
| Auth | Spring Security + JWT (jjwt 0.12.6), stateless sessions |
| API docs | springdoc-openapi 2.8.9 (Swagger UI at `/swagger-ui/index.html`) |
| Boilerplate | Lombok (`@Getter`, `@Setter`, `@RequiredArgsConstructor`, `@Slf4j`) |
| Health | Spring Boot Actuator (`/actuator/health`) |
| Testing | JUnit 5 + Mockito (service, Surefire) · `@WebMvcTest` controller tests (`spring-security-test`, Surefire) · ArchUnit `ArchitectureTest` (Surefire) · `@DataJpaTest` repository tests on Testcontainers PostgreSQL 15 (`*IT`, Failsafe at `verify`, skip without Docker) |
| Assertions | AssertJ (`assertThat`) |

**groupId:** `co.draai`  
**artifactId:** `employeeapi`  
**Base package:** `employeehub`

### JWT Details
- Access token contains `sub` (email) and `role` claim
- Secret via `${JWT_SECRET}`. Access-token expiry via `${JWT_ACCESS_EXPIRATION}` (default 900000ms = 15 min); refresh-token expiry via `${JWT_REFRESH_EXPIRATION}` (default 604800000ms = 7 days). `${JWT_EXPIRATION}` is honoured only as a legacy fallback for the access expiry.
- Login returns a `{accessToken, refreshToken}` pair. The refresh token is an opaque, server-tracked, SHA-256-hashed string that rotates on use (`POST /auth/refresh`) and can be revoked (`POST /auth/logout`); reuse of a revoked token revokes all of that user's sessions.
- `JwtAuthFilter` runs before `UsernamePasswordAuthenticationFilter`, extracts and validates the bearer access token
- Roles stored as `ROLE_<ROLENAME>` in `GrantedAuthority` (e.g. `ROLE_HR_ADMIN`)

### CORS
Configured in `Config.java` via `CorsFilter`. Allowed origins read from `${CORS_ALLOWED_ORIGINS}` (default: `http://localhost:3000,http://localhost:3001`).

### File Storage
Photos and documents stored on disk at `${UPLOAD_DIRECTORY}` (default `~/employeehub/uploads/`, Docker: `/app/photos/`). Served via `GET /employees/photo/{filename}` (public endpoint).

---

## Frontend — employeehub (port 3000)

| Concern | Choice |
|---|---|
| Framework | React 18.2 |
| Routing | react-router-dom **v7.14.0** |
| HTTP | axios ^1.14.0 |
| Build | react-scripts 5.0.1 (Create React App) |
| Styling | Plain CSS with CSS custom properties (no Tailwind, no MUI, no CSS-in-JS) |
| State | Local `useState` + `useCallback` per page; no global store |
| Icons | Bootstrap Icons (loaded via HTML `<link>`, not npm) |

---

## Frontend — hrdashboard (port 3001)

| Concern | Choice |
|---|---|
| Framework | React 18.2 |
| Routing | react-router-dom **v6.30.1** ← different major version from employeehub |
| HTTP | axios ^1.14.0 |
| Build | react-scripts 5.0.1 (Create React App) |
| Styling | Plain CSS with CSS custom properties (shared design language with employeehub) |
| State | Local `useState` + `useCallback` per page; no global store |
| Icons | Bootstrap Icons |

---

## Infrastructure

| Concern | Choice |
|---|---|
| Container runtime | Docker + Docker Compose |
| API container | eclipse-temurin:21-jre-alpine |
| Frontend containers | nginx:alpine serving React production builds |
| Database container | postgres:15-alpine |
| Internal network | `docker-net` bridge; services communicate by container name (`api`, `db`) |
| Volumes | `postgres_data` (DB), `employee_photos` (photo uploads) |
| Port mapping | DB host `5433` → container `5432`; 8080 (API), 3000 (frontend), 3001 (dashboard) |

### Build Flow (Docker)
1. `docker-compose up --build`
2. DB starts first (health-checked with `pg_isready`)
3. API waits for DB healthy, then builds with Maven multi-stage Dockerfile
4. On startup, `data.sql` seeds reference data + accounts (admin user, leave types, SA tax brackets, benefit types) via Spring `spring.sql.init` — there is no Java `DataSeeder` class
5. Both React apps built with Node 20 multi-stage Dockerfile, output served by Nginx
6. Frontends wait for API health before starting

---

## Current Constraints and Known Gaps

1. **Four reference endpoints still return raw entities:** `Department`, `Team`, `BenefitType`, and `PerformanceCycle`. The other employee-embedding and sensitive entity responses use DTOs. These four exceptions are recorded in `coding-best-practices.md` and `ArchitectureTest`; do not add more.

2. **Flyway owns the schema.** Migrations are in `src/main/resources/db/migration`; Hibernate uses `ddl-auto=validate` in local, Docker, and production configuration. Add a migration with every entity/schema change.

3. **Local Spring Security logging is DEBUG** in `application.yml`. Production deployments should set appropriate logger levels explicitly; a root-level INFO setting does not override explicit package logger levels.

4. **The frontends use different React Router majors:** employeehub uses v7 and hrdashboard uses v6. Keep each app's routing changes aligned with its installed version.

5. **The employeehub Nginx `/api/` proxy is unused.** The frontend sends requests to the build-time `REACT_APP_API_URL` directly.

6. **Backend tests have multiple tiers:** Mockito unit tests, `@WebMvcTest` controller tests, ArchUnit rules, and Testcontainers PostgreSQL repository tests. `mvnw verify` runs the repository tier when Docker is available. Frontend test coverage remains limited compared with the backend.

7. **API documentation is maintained in multiple forms.** Controllers/security rules define the behavior; `docs/api-contract.md` is the route/access overview, `employeeapi/docs/api.md` gives examples, and SpringDoc is the generated schema source. Refresh the frontend snapshots after backend contract changes.
