# Nezuko Repository Guide for AI Agents

## Overview
The nezuko repository is the **core open-source framework** of the Nezuko trading system. It contains the main Python codebase for backtesting trading strategies, importing historical data from crypto exchanges, running optimizations, and providing the API backend for the dashboard. It glues together the other repositories and makes them work together.

## Key Characteristics

### Central Framework
- **nezuko-live depends on this** - Changes here affect live trading
- **nezuko-rust integrates here** - Rust functions are called from this codebase
- **dashboard consumes this API** - Frontend uses the FastAPI routes and controller files. 

### Technology Stack
- **Python** - Primary language
- **FastAPI** - API framework for all routes
- **NumPy** - Array operations and calculations
- **keewee** - ORM for the database

## Development Workflow

### Making Changes
When implementing features or fixing bugs:

1. **Understand the scope** - Determine if other repositories such as the dashboard need updates
2. **Implement the code** in the appropriate module
3. **Write/update tests** - Maintain test coverage
4. **Run tests** to verify changes:
   ```bash
   cd-nezuko && pytest
   ```
5. **Consider nezuko-live** - Does this affect live trading?
6. **Update API routes** if needed - Follow FastAPI patterns
7. **Don't restart server** unless specifically asked

### Python Environment
Use the Nezuko Python interpreter:
```
/Users/salehmir/miniconda3/envs/nezuko3.12/bin/python
```

### Running Nezuko Backend
The API server provides routes for the dashboard:
```bash
# Stop any running process
pkill -f "nezuko run"

# Start Nezuko from bot directory (not nezuko/)
cd /Users/salehmir/codes/nezuko/dev-nezuko/bot
/Users/salehmir/miniconda3/envs/nezuko3.12/bin/nezuko run > /tmp/nezuko-output.log 2>&1 &

# Server runs at http://localhost:9001

# Check logs
tail -f /tmp/nezuko-output.log
```

**Important**: Don't restart Nezuko after code changes unless explicitly requested.

### Running Tests
Run the test suite after changes if asked.
```bash
cd-nezuko && pytest
```

If you've updated nezuko-rust, run tests after building:
```bash
cd /Users/salehmir/Codes/nezuko/dev-nezuko/nezuko-rust
./build-local.sh

cd /Users/salehmir/Codes/nezuko/dev-nezuko/nezuko
pytest
```

## Important Notes

### Debugging
- **Use `nh.debug()` for all debugging output** - Never use plain `print()`
- **Log format**: `[2024-12-06 18:23:12] ==> Your message here`
- Logs include timestamps and `==>` prefix
- Essential for debugging backtests and live trading sessions

### API Routes
- **Default to POST endpoints** unless specifically asked for GET
- Use FastAPI decorators and patterns
- Follow the structure of existing routes in `nezuko/routes/`
- Return proper HTTP status codes and JSON responses
- Handle errors gracefully

### Code Style
- Don't write comments for functions unless asked
- Never try to install new packages - assume they're already installed. if need to install new packages, ask me first.
- Follow existing patterns and conventions
- Maintain consistency with the current codebase
- Try to import only at the top of the file.

### Nezuko-Rust Integration
- When using Rust functions, **assume they exist** - don't add existence checks
- Update Python code to call new Rust implementations
- Build nezuko-rust locally and run tests to verify integration
- Performance-critical code should be delegated to nezuko-rust when possible

## File Structure
- `nezuko/` - Main source code
  - `indicators/` - Technical indicators
  - `modes/` - Backtest, optimize, import modes, monte carlo, etc
  - `routes/` - FastAPI route handlers
  - `services/` - data services, etc
  - `strategies/` - Base strategy classes
  - `store/` - State management
- `tests/` - Test suite
- `storage/` - Logs and temporary files
- `requirements.txt` - Python dependencies
- `setup.py` - Package configuration

## Testing Strategy

### Unit Tests
- Run `pytest` after every change if asked in the conversation.
- Maintain or improve test coverage
- Add tests for new features if asked in the conversation.
- Fix failing tests immediately

## Related Repositories
This repository is the foundation of the Nezuko ecosystem:
- **nezuko-live** - Depends heavily on nezuko for live trading
- **nezuko-rust** - Performance layer integrated into nezuko
- **dashboard-v1** - Frontend that consumes nezuko's API
- **bot** - Nezuko project instance that runs the framework
- **laravel-nezuko-trade** - Laravel project that contains the api1 backend of the nezuko-trade website.
- **go-nezuko-trade/backend** - Go project that contains the api2 backend of the nezuko-trade website.
- **go-nezuko-trade/frontend** - NuxtJS project that contains the frontend of the nezuko-trade website.
- **strategy-executor** - Go project that contains the strategy executor microservice used to execute strategies submitted by the users of the website.

