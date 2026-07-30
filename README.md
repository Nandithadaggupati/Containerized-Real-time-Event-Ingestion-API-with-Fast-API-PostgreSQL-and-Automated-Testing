# Real-Time Event Ingestion API

A robust, containerized, and highly scalable real-time event ingestion microservice built with **FastAPI**, **PostgreSQL**, and **SQLAlchemy ORM**. This service validates incoming event schemas dynamically, persists unstructured event payloads utilizing native PostgreSQL JSONB columns, enforces identity constraints, and is fully ready for multi-service deployment with Docker Compose.

---

## Architecture Overview

```
                          +---------------------------------------+
                          |            External Clients           |
                          +---+-------------------------------+---+
                              |                               |
                     (JSON POST /events)             (GET /events)
                              v                               v
            +-----------------+-------------------------------+-----------------+
            |                    FastAPI Ingestion API Server                    |
            |                                                                   |
            |  +--------------------+  No  +---------------------------------+  |
            |  | Pydantic Validation|----->|  HTTP 422 Unprocessable Content |  |
            |  +---------+----------+      +---------------------------------+  |
            |            | Yes                                                  |
            |            v                                                      |
            |  +--------------------+                                           |
            |  | SQLAlchemy ORM     |                                           |
            |  +---------+----------+                                           |
            +------------|------------------------------------------------------+
                         | (SQL INSERT / SELECT)
                         v
            +------------+------------+
            |   PostgreSQL Database   |
            |   (events table, JSONB) |
            +-------------------------+
```

1. **Client Request**: Clients stream event payloads via standard JSON HTTP requests.
2. **Dynamic Validation (Pydantic)**: Intercepts JSON inputs, validates constraints (e.g., event type length), and constructs safe, typed data transfer objects. Generates `event_id` (UUID4) and `timestamp` (UTC timezone-aware) defaults if omitted.
3. **Database Mapping (SQLAlchemy)**: Converts validated models into database records. Handles transient errors and transactional conflicts (e.g., duplicate `event_id` unique violations).
4. **Binary Ingestion (PostgreSQL)**: Persists metadata into strongly-typed indexed columns and variable telemetry data into the optimized JSONB column.

---

## Design Choices & Rationale

*   **FastAPI & Uvicorn**: FastAPI provides asynchronous request handling capabilities, automatic interactive documentation (Swagger UI/OpenAPI), and high performance matching NodeJS or Go, serving as a rapid, lightweight entry point.
*   **Pydantic v2**: High-performance validation engine utilizing Rust core routines. Schema structures are strongly-typed, preventing malformed telemetry data from entering the database.
*   **PostgreSQL & JSONB**: Provides transactional ACID guarantees. Relational metadata columns (like `event_id`, `event_type`, `timestamp`) are indexed for fast searching, while arbitrary client payloads are saved into PostgreSQL's binary JSONB format, supporting query flexibility and optimal query performance.
*   **SQLAlchemy 2.0 ORM**: Utilizes object-relational mapping patterns to prevent SQL injections and abstract database connection management.
*   **SQLite Testing Adapter**: Registered custom SQLAlchemy compilation rules to compile PostgreSQL `UUID` as `CHAR(36)` and `JSONB` as `TEXT` in SQLite. This enables the complete integration/unit test suite to run in-memory without requiring local PostgreSQL setup.
*   **Startup Dependency Orchestration**: Built-in retry loops inside the API startup code complement Docker Compose's `service_healthy` rule, ensuring the database service is fully accepting TCP connections before schema generation occurs.
*   **Multi-Stage Dockerfile**: Implemented a two-stage build to isolate compilation tools (like GCC and header files) within the builder stage. This results in a minimal final production runtime image containing only required dependencies.

---

## Prerequisites

*   [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for containerized setup)
*   [Python 3.9+](https://www.python.org/downloads/) (for running tests locally without Docker)

---

## Getting Started

### 1. Configure Environment Variables
Copy the template `.env.example` file to `.env`:
```bash
cp .env.example .env
```
*(The default values are configured to work seamlessly out-of-the-box for Docker environments.)*

### 2. Deploy Services with Docker Compose
To build and start both the PostgreSQL database and the API service in the background:
```bash
docker-compose up --build -d
```
Docker Compose will download the PostgreSQL image, set up persistent volumes, check database health, build the API container, and run the FastAPI server on port `8000`.

To inspect logs:
```bash
docker-compose logs -f
```

---

## API Reference

Interactive OpenAPI documentation is automatically served at [http://localhost:8000/docs](http://localhost:8000/docs).

### 1. Health Check
Verifies connectivity between the API container and the PostgreSQL database.
*   **Method**: `GET`
*   **Route**: `/health`
*   **Success Response**: `200 OK`
    ```json
    {
      "status": "healthy",
      "database": "connected"
    }
    ```
*   **Failure Response**: `500 Internal Server Error`

### 2. Ingest Event
Accepts a JSON payload representing a telemetry event.
*   **Method**: `POST`
*   **Route**: `/events`
*   **Request Payload**:
    *   `event_type` (Required): String (minimum length: 1).
    *   `payload` (Required): Dict / JSON object.
    *   `event_id` (Optional): String (UUID4 format). Automatically generated if omitted.
    *   `timestamp` (Optional): ISO 8601 DateTime (UTC). Automatically generated if omitted.

    *Example Request Body:*
    ```json
    {
      "event_type": "user_purchase",
      "payload": {
        "user_id": "usr_9872",
        "item": "wireless_headphones",
        "price": 89.99
      }
    }
    ```

*   **Success Response**: `201 Created`
    ```json
    {
      "id": "fa2c64e5-9467-42c2-b5e1-8f5c35cf0f88",
      "event_id": "5bcf68b1-3e4b-4c74-8b0f-8cfa5c2691b0",
      "event_type": "user_purchase",
      "timestamp": "2026-07-30T16:15:30.123456Z",
      "payload": {
        "user_id": "usr_9872",
        "item": "wireless_headphones",
        "price": 89.99
      }
    }
    ```

*   **Failure Responses**:
    *   `422 Unprocessable Content`: If required fields are missing or type assertions fail.
    *   `400 Bad Request`: If a duplicate `event_id` is supplied.

### 3. Retrieve Events
Retrieves a paginated and filterable list of ingested events.
*   **Method**: `GET`
*   **Route**: `/events`
*   **Query Parameters**:
    *   `skip` (Optional): Number of records to skip (default: `0`).
    *   `limit` (Optional): Number of records to return (default: `10`, maximum: `100`).
    *   `event_type` (Optional): Filter events by type (e.g., `?event_type=user_purchase`).

    *Example Request:*
    ```bash
    curl "http://localhost:8000/events?limit=2&event_type=user_purchase"
    ```

*   **Success Response**: `200 OK`
    ```json
    [
      {
        "id": "fa2c64e5-9467-42c2-b5e1-8f5c35cf0f88",
        "event_id": "5bcf68b1-3e4b-4c74-8b0f-8cfa5c2691b0",
        "event_type": "user_purchase",
        "timestamp": "2026-07-30T16:15:30.123Z",
        "payload": {
          "user_id": "usr_9872",
          "item": "wireless_headphones",
          "price": 89.99
        }
      }
    ]
    ```

---

## Running Tests Locally

Automated tests are located in the `tests/` directory.

### 1. Set Up Virtual Environment
```bash
python -m venv venv
source venv/Scripts/activate # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Execute Pytest
To run unit and integration tests:
```bash
pytest -v
```

To run tests with code coverage metrics:
```bash
pytest -v --cov=src --cov-report=term-missing
```
