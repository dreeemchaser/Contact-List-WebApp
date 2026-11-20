# Request flow diagrams

These diagrams show representative flows implemented on `master`. API responses use the `ApiResponse` envelope; exact fields are documented in [api-contract.md](../../../docs/api-contract.md) and the live OpenAPI endpoint.

## Login and refresh-token rotation

```mermaid
sequenceDiagram
    participant Client
    participant AuthController
    participant AuthenticationManager
    participant EmployeeStore
    participant TokenServices

    Client->>AuthController: POST /auth/login (email, password)
    AuthController->>AuthenticationManager: authenticate credentials
    AuthenticationManager->>EmployeeStore: load employee by email
    EmployeeStore-->>AuthenticationManager: Employee principal
    AuthenticationManager-->>AuthController: authenticated principal
    AuthController->>TokenServices: issue access JWT and refresh token
    TokenServices-->>AuthController: access token + opaque refresh token
    AuthController-->>Client: success response with token pair
    Client->>AuthController: POST /auth/refresh (refresh token)
    AuthController->>TokenServices: rotate refresh token and issue access token
    TokenServices-->>AuthController: replacement token pair
    AuthController-->>Client: success response with replacement pair
```

## Protected employee read

```mermaid
sequenceDiagram
    participant Client
    participant JwtAuthFilter
    participant EmployeeController
    participant EmployeeService
    participant EmployeeRepository

    Client->>JwtAuthFilter: GET /employees (Bearer access token)
    JwtAuthFilter->>JwtAuthFilter: validate JWT and set principal
    JwtAuthFilter->>EmployeeController: continue request
    EmployeeController->>EmployeeService: request employee page
    EmployeeService->>EmployeeRepository: query page
    EmployeeRepository-->>EmployeeService: page of employees
    EmployeeService-->>EmployeeController: mapped response data
    EmployeeController-->>Client: ApiResponse containing page
```

## Document download authorization

```mermaid
sequenceDiagram
    participant Client
    participant JwtAuthFilter
    participant DocumentController
    participant DocumentService
    participant FileStorage

    Client->>JwtAuthFilter: GET /documents/{id}/download
    JwtAuthFilter->>JwtAuthFilter: validate token and set principal
    JwtAuthFilter->>DocumentController: continue request
    DocumentController->>DocumentService: request download as principal
    DocumentService->>DocumentService: check owner, role, and access level
    DocumentService->>FileStorage: read authorized file
    FileStorage-->>DocumentService: file content
    DocumentService-->>DocumentController: file resource
    DocumentController-->>Client: file response
```
