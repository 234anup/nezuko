from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

import nezuko.helpers as nh
from nezuko.modes.live_mode import LiveMode, TradingState
from nezuko.models import Route
from nezuko.services import logger

router = APIRouter(prefix="/live", tags=["Live Trading"])

class LiveSessionRequest(BaseModel):
    routes: List[Dict[str, Any]]
    data_routes: List[Dict[str, Any]] = []
    paper_mode: bool = True
    config: Dict[str, Any] = {}

# Global singleton
live_session: Optional[LiveMode] = None

@router.post("/start")
async def start_live_session(request: LiveSessionRequest):
    """Start a new live trading session."""
    global live_session
    
    if live_session and live_session.is_running:
        return JSONResponse({
            "status": "error",
            "message": "Live session already running"
        }, status_code=400)
        
    try:
        # Create new session (LiveMode expects list of dicts)
        live_session = LiveMode(
            routes=request.routes,
            data_routes=request.data_routes,
            paper_mode=request.paper_mode,
            live_config=request.config
        )
        
        # Start in background task
        import asyncio
        asyncio.create_task(live_session.start())
        
        return JSONResponse({
            "status": "success", 
            "message": "Live session started",
            "session_state": live_session.get_state()
        })
        
    except Exception as e:
        logger.error(f"Failed to start live session: {e}")
        import traceback
        traceback.print_exc()
        return JSONResponse({
            "status": "error",
            "message": str(e)
        }, status_code=500)

@router.post("/stop")
async def stop_live_session():
    """Stop the current live trading session."""
    global live_session
    
    if not live_session or not live_session.is_running:
        return JSONResponse({
            "status": "success",
            "message": "No live session running"
        })
        
    try:
        await live_session.stop()
        live_session = None
        
        return JSONResponse({
            "status": "success",
            "message": "Live session stopped"
        })
    except Exception as e:
        logger.error(f"Error stopping live session: {e}")
        return JSONResponse({
            "status": "error",
            "message": str(e)
        }, status_code=500)

@router.post("/pause")
async def pause_live_session():
    """Pause the current live trading session."""
    global live_session
    
    if not live_session or not live_session.is_running:
        return JSONResponse({
            "status": "error",
            "message": "No active live session to pause"
        }, status_code=400)
    
    try:
        await live_session.pause()
        return JSONResponse({
            "status": "success",
            "message": "Live session paused"
        })
    except Exception as e:
        logger.error(f"Error pausing live session: {e}")
        return JSONResponse({
            "status": "error",
            "message": str(e)
        }, status_code=500)

@router.post("/resume")
async def resume_live_session():
    """Resume a paused live trading session."""
    global live_session
    
    if not live_session:
        return JSONResponse({
            "status": "error",
            "message": "No live session available"
        }, status_code=400)
    
    try:
        await live_session.resume()
        return JSONResponse({
            "status": "success",
            "message": "Live session resumed"
        })
    except Exception as e:
        logger.error(f"Error resuming live session: {e}")
        return JSONResponse({
            "status": "error",
            "message": str(e)
        }, status_code=500)

@router.get("/status")
def get_live_status():
    """Get the current status of the live trading session."""
    global live_session
    
    if not live_session:
        return JSONResponse({
            "status": "success",
            "data": {
                "is_running": False,
                "session": None
            }
        })
    
    return JSONResponse({
        "status": "success",
        "data": {
            "is_running": live_session.is_running,
            "state": live_session.get_state(),
            "stats": live_session.get_stats()
        }
    })

@router.get("/stats")
def get_live_stats():
    """Get detailed statistics for the current live trading session."""
    global live_session
    
    if not live_session:
        return JSONResponse({
            "status": "error",
            "message": "No active live session"
        }, status_code=400)
    
    return JSONResponse({
        "status": "success",
        "data": live_session.get_stats()
    })

@router.get("/state")
def get_live_state():
    """Get the current state/configuration of the live trading session."""
    global live_session
    
    if not live_session:
        return JSONResponse({
            "status": "error",
            "message": "No active live session"
        }, status_code=400)
    
    return JSONResponse({
        "status": "success",
        "data": live_session.get_state()
    })
