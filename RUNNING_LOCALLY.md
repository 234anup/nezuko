# Running Nezuko Locally

This guide explains how to run the Nezuko trading bot locally on your machine.

## Prerequisites

1.  **Docker Desktop**: Required for the database (Postgres) and caching (Redis) services.
    *   [Download Docker Desktop](https://www.docker.com/products/docker-desktop/)
2.  **Python 3.10+**: Required to run the Nezuko application.
    *   [Download Python](https://www.python.org/downloads/)

## Quick Start

We have provided a helper script to automate the process.

1.  Open your terminal.
2.  Navigate to the `my-bot` directory:
    ```bash
    cd my-bot
    ```
3.  Make the script executable (only needed once):
    ```bash
    chmod +x run_local.sh
    ```
4.  Run the script:
    ```bash
    ./run_local.sh
    ```

This script will:
*   Start the necessary Docker containers (Postgres & Redis).
*   Install/Update the Nezuko python package and dependencies.
*   Start the Nezuko application.

## Manual Steps

If you prefer to run things manually, follow these steps:

### 1. Start Backing Services

In the `my-bot` directory, start the database and redis using Docker Compose:

```bash
cd my-bot
docker-compose up -d
```

### 2. Install Nezuko

It is recommended to use a virtual environment.

```bash
# From the root of the nezuko repository
python3 -m venv venv
source venv/bin/activate  # On Windows use `venv\Scripts\activate`

pip install -r requirements.txt
pip install -e .
```

### 3. Run the Application

You must run the `nezuko` command from within a valid project folder (like `my-bot`).

```bash
cd my-bot
nezuko run
```

Access the application dashboard at `http://localhost:9000` (default) or the port configured in your `.env` file.
