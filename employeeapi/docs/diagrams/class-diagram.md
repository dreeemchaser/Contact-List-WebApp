# Application structure diagram

This is a domain-level view of the current API. It focuses on the main request path and representative modules; see [architecture.md](../architecture.md) and [data-model-uml.md](../../../docs/data-model-uml.md) for broader inventories.

```mermaid
classDiagram
    class EmployeeController {
        +getEmployees(...) ApiResponse~Page~EmployeeResponse~~
        +createEmployee(EmployeeRequest) ApiResponse~EmployeeResponse~
        +uploadPhoto(id, file) ApiResponse~String~
        +offboard(id, request) ApiResponse~EmployeeResponse~
    }
    class EmployeeService {
        +getAllEmployees(...) Page~EmployeeResponse~
        +createEmployee(EmployeeRequest) EmployeeResponse
        +uploadPhoto(id, file) String
        +offboard(id, request) EmployeeResponse
    }
    class EmployeeRepository
    class Employee
    class EmployeeRequest
    class EmployeeResponse
    class ApiResponse
    class SecurityConfig
    class JwtAuthFilter
    class AuthController
    class RefreshTokenService
    class AttendanceController
    class DocumentController
    class TaxBracketController
    class NotificationController

    EmployeeController --> EmployeeService
    EmployeeService --> EmployeeRepository
    EmployeeRepository --> Employee
    EmployeeController ..> EmployeeRequest
    EmployeeController ..> EmployeeResponse
    EmployeeController ..> ApiResponse
    SecurityConfig --> JwtAuthFilter
    AuthController --> RefreshTokenService
    AttendanceController --> EmployeeService
    DocumentController --> EmployeeService
```

Controllers return API envelopes and response DTOs for employee-facing data. A small set of reference-data endpoints intentionally returns entities directly; see `coding-best-practices.md` for the current exceptions.
