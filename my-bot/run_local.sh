#!/bin/bash

# Ensure we are in the directory where the script is located
cd "$(dirname "$0")"

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
  echo "Error: Docker is not running. Please start Docker Desktop and try again."
  exit 1
fi

echo "Step 1: Starting backing services (Postgres & Redis)..."
docker-compose up -d

# Check if docker-compose succeeded
if [ $? -ne 0 ]; then
    echo "Error: Failed to start docker-compose services."
    exit 1
fi

echo "Step 2: Installing/Updating Nezuko..."
# Navigate to the root of the repository to install the package
cd ..
# Check if a virtual environment is active; if not, warn the user but proceed (or could attempt to create one)
if [[ -z "$VIRTUAL_ENV" ]]; then
    echo "Warning: No virtual environment detected. Installing packages globally or to user directory."
fi

# Install requirements and the package in editable mode
pip install -r requirements.txt
pip install -e .

if [ $? -ne 0 ]; then
    echo "Error: Failed to install dependencies."
    exit 1
fi

echo "Step 3: Starting Nezuko..."
# Navigate back to my-bot to run the command, as validate_cwd() requires it
/Users/anupthapa/Downloads/nezuko/venv/bin/activate
cd my-bot

../venv/bin/nezuko run