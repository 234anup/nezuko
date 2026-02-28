"""
Routes for LiveMode REST API.

Serves as the main entry point for all live trading operations including
starting/stopping sessions, pausing/resuming, and retrieving status.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import asyncio
import json

from nezuko.controllers.live_controller import (
    router as live_controller,
    live_session,
)
from nezuko.services import logger

# Include the live trading controller
__all__ = ['router']

def get_live_routes():
    """Get all live trading routes."""
    router = APIRouter(prefix="/api", tags=["Live Trading"])
    
    # Include the live controller routes
    router.include_router(live_controller)
    
    return router


# Alternative direct route registration for FastAPI apps
live_router = APIRouter(prefix="/live", tags=["Live Trading"])

# Re-export all endpoints from live_controller
from nezuko.controllers.live_controller import (
    start_live_session,
    stop_live_session,
    pause_live_session,
    resume_live_session,
    get_live_status,
    get_live_stats,
    get_live_state,
    LiveSessionRequest,
)

# Register endpoints
live_router.add_api_route(
    "/start",
    start_live_session,
    methods=["POST"],
    description="Start a new live trading session"
)

live_router.add_api_route(
    "/stop",
    stop_live_session,
    methods=["POST"],
    description="Stop the current live trading session"
)

live_router.add_api_route(
    "/pause",
    pause_live_session,
    methods=["POST"],
    description="Pause the live trading session"
)

live_router.add_api_route(
    "/resume",
    resume_live_session,
    methods=["POST"],
    description="Resume a paused live trading session"
)

live_router.add_api_route(
    "/status",
    get_live_status,
    methods=["GET"],
    description="Get the current status of the live trading session"
)

live_router.add_api_route(
    "/stats",
    get_live_stats,
    methods=["GET"],
    description="Get detailed statistics for the live trading session"
)

live_router.add_api_route(
    "/state",
    get_live_state,
    methods=["GET"],
    description="Get the current state and configuration of the live trading session"
)
