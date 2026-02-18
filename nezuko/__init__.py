import warnings
import pkg_resources
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from nezuko.services.web import fastapi_app
import nezuko.helpers as jh

# import cli to register the routes. Do NOT remove this import.
from nezuko.cli import cli


# to silent stupid pandas warnings
warnings.simplefilter(action='ignore', category=FutureWarning)

# get the nezuko directory
NEZUKO_DIR = pkg_resources.resource_filename(__name__, '')

# load homepage
@fastapi_app.get("/")
async def index():
    return FileResponse(f"{NEZUKO_DIR}/static/index.html")


@fastapi_app.on_event("shutdown")
def shutdown_event():
    from nezuko.services.db import database
    database.close_connection()
    # terminate the lsp server
    from nezuko.services.lsp import terminate_lsp_server
    terminate_lsp_server()


# # # # # # # # # # # # # # # # # # # # # # # # # # # #
# Routes
# # # # # # # # # # # # # # # # # # # # # # # # # # # #
from nezuko.controllers.websocket_controller import router as websocket_router
from nezuko.controllers.optimization_controller import router as optimization_router
from nezuko.controllers.monte_carlo_controller import router as monte_carlo_router
from nezuko.controllers.exchange_controller import router as exchange_router
from nezuko.controllers.backtest_controller import router as backtest_router
from nezuko.controllers.candles_controller import router as candles_router
from nezuko.controllers.strategy_controller import router as strategy_router
from nezuko.controllers.auth_controller import router as auth_router
from nezuko.controllers.config_controller import router as config_router
from nezuko.controllers.notification_controller import router as notification_router
from nezuko.controllers.system_controller import router as system_router
from nezuko.controllers.file_controller import router as file_router
from nezuko.controllers.lsp_controller import router as lsp_router
from nezuko.controllers.closed_trade_controller import router as closed_trade_router
from nezuko.controllers.order_controller import router as order_router
from nezuko.controllers.tabs_controller import router as tabs_router

# register routers
fastapi_app.include_router(websocket_router)
fastapi_app.include_router(optimization_router)
fastapi_app.include_router(monte_carlo_router)
fastapi_app.include_router(exchange_router)
fastapi_app.include_router(backtest_router)
fastapi_app.include_router(candles_router)
fastapi_app.include_router(strategy_router)
fastapi_app.include_router(auth_router)
fastapi_app.include_router(config_router)
fastapi_app.include_router(notification_router)
fastapi_app.include_router(system_router)
fastapi_app.include_router(file_router)
fastapi_app.include_router(lsp_router)
fastapi_app.include_router(closed_trade_router)
fastapi_app.include_router(order_router)
fastapi_app.include_router(tabs_router)

# # # # # # # # # # # # # # # # # # # # # # # # # # # #
# Live Trade Plugin
# # # # # # # # # # # # # # # # # # # # # # # # # # # #
if jh.has_live_trade_plugin():
    from nezuko.controllers.live_controller import router as live_router
    fastapi_app.include_router(live_router)


# # # # # # # # # # # # # # # # # # # # # # # # # # # #
# Static Files (Must be loaded at the end to prevent overlapping with API endpoints)
# # # # # # # # # # # # # # # # # # # # # # # # # # # #
fastapi_app.mount("/", StaticFiles(directory=f"{NEZUKO_DIR}/static"), name="static")
