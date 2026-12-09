# Text-to-SQL Application

## Overview

The Text-to-SQL application is an AI-powered system that converts natural-language questions into SQL queries, executes them against a PostgreSQL database, and returns results in an easy-to-understand natural-language format.

The application uses **LangGraph** to orchestrate multiple specialized agents, with Human-in-the-Loop (HITL) mechanisms for clarification and SQL approval.

### High-Level Architecture

```mermaid
flowchart TD
    A[User] --> B[User Query]
    B --> C[Query Analyzer]

    C --> D{Clarification Required?}
    D -- Yes --> E[Human Clarification]
    E --> C
    D -- No --> F[Schema Retriever]

    F --> G[Database Schema]
    G --> H[SQL Generator]

    H --> I[SQL Validator]
    I --> J{SQL Valid?}

    J -- No --> K[SQL Regeneration]
    K --> I

    J -- Yes --> L{Human Approval Required?}

    L -- Edit --> M[User Edits SQL]
    M --> I

    L -- Reject --> N[Stop Execution]
    L -- Approve --> O[SQL Executor]

    O --> P[PostgreSQL Database]
    P --> Q[Query Results]
    Q --> R[Natural Language Response]
    R --> S[User]
```

### Agent Responsibilities

| Component | Responsibility |
|---|---|
| Query Analyzer | Understands the user's question and identifies intent, entities, filters, aggregations, ranking, sorting, and limits. |
| Clarification Handler | Requests additional information when the user's question is ambiguous or incomplete. |
| Schema Retriever | Retrieves relevant database tables, columns, primary keys, foreign keys, and relationships. |
| SQL Generator | Generates SQL queries using the analyzed query and retrieved database schema. |
| SQL Validator | Validates the generated SQL for syntax errors, schema compatibility, and other query issues. |
| SQL Regenerator | Regenerates the SQL query when validation fails or corrections are required. |
| Human Approval | Allows users to approve, edit, or reject the generated SQL before execution. |
| SQL Executor | Executes the approved SQL query against PostgreSQL. |
| Response Generator | Converts database results into a user-friendly natural-language response. |

### Workflow Explanation

**1. Query Analysis**

The Query Analyzer uses an LLM to understand the user's natural-language question.

It extracts structured information such as:

- Query intent
- Target entity
- Filters and conditions
- Aggregation requirements
- Ranking and sorting criteria
- Result limits

If the query is ambiguous, the system asks the user for clarification and re-analyzes the updated question.

**2. Schema Retrieval**

The Schema Retriever identifies the relevant database tables and relationships required to answer the user's question.

It uses database metadata to understand:

- Available tables
- Table columns and data types
- Primary keys
- Foreign keys
- Relationships between tables

Only the relevant schema information is passed to the SQL Generator.

**3. SQL Generation**

The SQL Generator receives:

- Original user query
- Query analysis
- Retrieved database schema

It generates an SQL query based on the user's requirements and the available database structure.

**4. SQL Validation**

The SQL Validator checks the generated query before execution.

Validation includes:

- SQL syntax validation
- Table and column availability
- Schema compatibility
- Query structure validation

If validation fails, the SQL is sent back for regeneration and validation.

**5. Human-in-the-Loop Approval**

Before executing the SQL query, the application provides a human approval mechanism.

The user can perform one of three actions:

- **Approve:** Proceed with SQL execution.
- **Edit:** Modify the generated SQL and send it for validation again.
- **Reject:** Stop the execution process.

This provides control over the SQL queries executed against the database.

**6. SQL Execution**

Once approved, the SQL Executor executes the validated query against the PostgreSQL database and retrieves the results.

**7. Natural-Language Response**

The Response Generator converts the SQL execution results into a readable natural-language response instead of returning raw database records.

For example:

**User Query:**

"List the top 5 patients from Star Health, ranked by total claim amount."

**Generated SQL:**

```sql
SELECT
    p.patient_id,
    p.patient_name,
    SUM(c.claim_amount) AS total_claim_amount
FROM patients p
JOIN claims c
    ON p.patient_id = c.patient_id
JOIN insurance_companies ic
    ON p.company_id = ic.company_id
WHERE ic.company_name = 'Star Health'
GROUP BY p.patient_id, p.patient_name
ORDER BY total_claim_amount DESC
LIMIT 5;
```

**Final Response:**

"The top 5 patients from Star Health have been identified based on their total claim amounts."

### Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend development |
| LangGraph | Agent orchestration and workflow management |
| LangChain | LLM integration and prompt management |
| Ollama | Local LLM execution |
| Qwen 2.5 | Language model for query understanding and SQL generation |
| PostgreSQL | Relational database |
| Psycopg2 | PostgreSQL connectivity |
| Pydantic Settings | Application configuration management |


## Installation, Setup & Deployment

The application is containerized using Docker to simplify installation, configuration, and deployment. Docker allows the application to run in a consistent environment without requiring developers to manually install all Python dependencies.

### 1. Prerequisites

Ensure the following tools are installed:

- Python (only required if running locally without Docker)
- Docker Desktop (Windows/Mac) or Docker Engine (Linux)
- Docker Compose
- Git
- PostgreSQL (if using an externally hosted database)

Verify Docker installation:

```bash
docker --version
docker compose version
```

### 2. Clone the Repository

Clone the project repository:

```bash
git clone <YOUR_REPOSITORY_URL>
```

Navigate to the project directory:

```bash
cd <PROJECT_DIRECTORY>
```

### 3. Configure Environment Variables

Create a `.env` file in the project root directory by referring `.env.example` file.

Configure the required application and database settings.

Example:

```env
# Database Configuration
SQL_DB_HOST=<DATABASE_HOST>
SQL_DB_PORT=5432
SQL_DB_NAME=<DATABASE_NAME>
SQL_DB_USER=<DATABASE_USERNAME>
SQL_DB_PASSWORD=<DATABASE_PASSWORD>

# Ollama Configuration
SQL_OLLAMA_URL="http://localhost:11434"
SQL_OLLAMA_MODEL_NAME=qwen2.5:3b
```

Update the values according to your environment.

**Important:** Do not commit the `.env` file or expose database credentials in the repository. Use environment variables or a secure secrets-management solution for production deployments.

### 4. Build Docker Images

Build the application Docker image using Docker Compose:

```bash
docker compose build
```

This command builds the Docker images using the configurations defined in the Docker Compose file.

### 5. Start the Application

Start the application containers:

```bash
docker compose up -d
```

The `-d` option runs the containers in detached mode.

To view running containers:

```bash
docker compose ps
```

### 6. Verify Application Deployment

Check the application logs:

```bash
docker compose logs -f
```

To view logs for a particular service:

```bash
docker compose logs -f <SERVICE_NAME>
```

Once the application is running, access its API using the configured host and port:

```text
http://localhost:<APPLICATION_PORT>
```

If FastAPI Swagger documentation is enabled:

```text
http://localhost:<APPLICATION_PORT>/docs
```

### 7. Stop the Application

Stop and remove the running containers:

```bash
docker compose down
```

To rebuild the application after making code changes:

```bash
docker compose up -d --build
```

### 8. Useful Docker Commands

| Command | Description |
|---|---|
| `docker compose build` | Build application images |
| `docker compose up -d` | Start containers in the background |
| `docker compose down` | Stop and remove containers |
| `docker compose ps` | Display container status |
| `docker compose logs -f` | Monitor application logs |
| `docker compose restart` | Restart services |
| `docker compose up -d --build` | Rebuild and restart services |
| `docker images` | List available Docker images |
| `docker ps` | List running containers |

### 9. Deployment Notes

- Configure database connectivity before starting the application.
- Ensure the PostgreSQL database is accessible from the application container.
- Ensure the configured Ollama model is available to the application.
- Configure the required environment variables before deployment.
- For production deployment, configure appropriate network access, secrets, logging, and resource limits.

**Note:** Actual service names, ports, environment variables, and database deployment configuration should match the project's Dockerfile and Docker Compose configuration.



### Key Features

- Natural-language-to-SQL conversion
- LLM-based query understanding
- Dynamic database schema retrieval
- Context-aware SQL generation
- SQL validation and regeneration
- Human-in-the-Loop query clarification
- Human approval before SQL execution
- PostgreSQL integration
- Natural-language result generation
- LangGraph-based workflow orchestration

### Design Approach

The application follows a modular, agent-based architecture. Each agent is responsible for a specific task, making the system easier to maintain, debug, extend, and test.

LangGraph manages the execution flow, conditional routing, retry loops, and human intervention points. This ensures that SQL queries are analyzed, generated, validated, and approved before they reach the database.
