from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

import nezuko.helpers as nh
from nezuko.modes.live_mode import LiveMode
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
        
        # Start in background task? 
        # LiveMode.start() is an async loop. We should create a task.
        import asyncio
        asyncio.create_task(live_session.start())
        
        return JSONResponse({
            "status": "success", 
            "message": "Live session started"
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
    global live_session
    
    if not live_session or not live_session.is_running:
        return JSONResponse({
            "status": "success",
            "message": "No live session running"
        })
        
    await live_session.stop()
    live_session = None
    
    return JSONResponse({
        "status": "success",
        "message": "Live session stopped"
    })

@router.get("/status")
def get_live_status():
    global live_session
    
    is_running = live_session is not None and live_session.is_running
    
    return JSONResponse({
        "is_running": is_running,
        "paper_mode": live_session.paper_mode if is_running else None
    })
