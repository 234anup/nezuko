import sys
import os

sys.path.insert(0, os.path.abspath('nezuko'))

# mock fastapi to avoid module errors in this env
import sys, types
fastapi = types.ModuleType('fastapi')
fastapi.responses = types.ModuleType('fastapi.responses')
fastapi.responses.FileResponse = lambda *a, **k: None
fastapi.staticfiles = types.ModuleType('fastapi.staticfiles')
fastapi.staticfiles.StaticFiles = lambda *a, **k: None
sys.modules['fastapi'] = fastapi
sys.modules['fastapi.responses'] = fastapi.responses
sys.modules['fastapi.staticfiles'] = fastapi.staticfiles

# mock pass import in nezuko/services/web.py
fastapi.FastAPI = lambda *a, **k: type('MockApp', (), {'add_middleware': lambda *args, **kwargs: None, 'get': lambda *args, **kwargs: lambda f: f, 'post': lambda *args, **kwargs: lambda f: f, 'on_event': lambda *args, **kwargs: lambda f: f, 'include_router': lambda *args, **kwargs: None, 'mount': lambda *args, **kwargs: None})()
fastapi.middleware = types.ModuleType('fastapi.middleware')
fastapi.middleware.cors = types.ModuleType('fastapi.middleware.cors')
fastapi.middleware.cors.CORSMiddleware = None
sys.modules['fastapi.middleware'] = fastapi.middleware
sys.modules['fastapi.middleware.cors'] = fastapi.middleware.cors
fastapi.Header = lambda *a, **k: None

# mock pydantic
pydantic = types.ModuleType('pydantic')
pydantic.BaseModel = type('BaseModel', (), {})
sys.modules['pydantic'] = pydantic

starlette = types.ModuleType('starlette')
starlette.responses = types.ModuleType('starlette.responses')
class JSONResponse:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code
starlette.responses.JSONResponse = JSONResponse
sys.modules['starlette'] = starlette
sys.modules['starlette.responses'] = starlette.responses

import nezuko.controllers.exchange_controller as ec

print(ec.get_exchange_supported_symbols('Dukascopy Forex').content)

