from typing import Optional
from fastapi import APIRouter, Header
from starlette.responses import JSONResponse
from nezuko.repositories import candle_repository
from nezuko.services import auth as authenticator
from nezuko.services.multiprocessing import process_manager
from nezuko.services.web import ImportCandlesRequestJson, CancelRequestJson, GetCandlesRequestJson, DeleteCandlesRequestJson, UploadCandlesRequestJson
import nezuko.helpers as nh

router = APIRouter(prefix="/candles", tags=["Candles"])


@router.post("/import")
def import_candles(request_json: ImportCandlesRequestJson, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """
    Import candles for a specific exchange and symbol
    """
    nh.validate_cwd()

    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    from nezuko.modes import import_candles_mode

    process_manager.add_task(
        import_candles_mode.run, 
        request_json.id, 
        request_json.exchange, 
        request_json.symbol,
        request_json.start_date
    )

    return JSONResponse({'message': 'Started importing candles...'}, status_code=202)


@router.post("/cancel-import")
def cancel_import_candles(request_json: CancelRequestJson, authorization: Optional[str] = Header(None)):
    """
    Cancel an import candles process
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    process_manager.cancel_process(request_json.id)

    return JSONResponse({'message': f'Candles process with ID of {request_json.id} was requested for termination'},
                        status_code=202)


@router.post("/clear-cache")
def clear_candles_database_cache(authorization: Optional[str] = Header(None)):
    """
    Clear the candles database cache
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    from nezuko.services.cache import cache
    cache.flush()

    return JSONResponse({
        'status': 'success',
        'message': 'Candles database cache cleared successfully',
    }, status_code=200)


@router.post("/get")
def get_candles(json_request: GetCandlesRequestJson, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """
    Get candles for a specific exchange, symbol, and timeframe
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    nh.validate_cwd()

    from nezuko.modes.data_provider import get_candles as gc

    arr = gc(json_request.exchange, json_request.symbol, json_request.timeframe)

    return JSONResponse({
        'id': json_request.id,
        'data': arr
    }, status_code=200)


@router.post("/existing")
def get_existing_candles(authorization: Optional[str] = Header(None)) -> JSONResponse:
    """
    Get all existing candles in the database
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()
    
    try:
        data = candle_repository.get_existing_candles()
        return JSONResponse({'data': data}, status_code=200)
    except Exception as e:
        return JSONResponse({'error': str(e)}, status_code=500)


@router.post("/delete")
def delete_candles(json_request: DeleteCandlesRequestJson, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """
    Delete candles for a specific exchange and symbol
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    try:
        candle_repository.delete_candles_from_db(json_request.exchange, json_request.symbol)
        return JSONResponse({'message': 'Candles deleted successfully'}, status_code=200)
    except Exception as e:
        return JSONResponse({'error': str(e)}, status_code=500)


@router.post("/upload-csv")
def upload_csv_candles(request_json: UploadCandlesRequestJson, authorization: Optional[str] = Header(None)) -> JSONResponse:
    """
    Upload historical candle data from CSV content and import into the database.

    CSV must have columns: timestamp (or date/time/unix), open, high, low, close, volume
    Column names are case-insensitive.

    After importing, the data can be used for backtesting just like exchange-imported candles.
    """
    if not authenticator.is_valid_token(authorization):
        return authenticator.unauthorized_response()

    nh.validate_cwd()

    try:
        from nezuko.services.upload_candles import import_candles_from_csv

        result = import_candles_from_csv(
            content=request_json.csv_content,
            exchange=request_json.exchange,
            symbol=request_json.symbol,
            timeframe=request_json.timeframe,
            on_conflict=request_json.on_conflict
        )

        return JSONResponse(result, status_code=200)

    except ValueError as e:
        return JSONResponse({
            'success': False,
            'error': str(e),
            'message': f'CSV validation failed: {e}'
        }, status_code=400)
    except Exception as e:
        return JSONResponse({
            'success': False,
            'error': str(e),
            'message': f'Failed to import candles: {e}'
        }, status_code=500)


@router.post("/upload-csv-file")
async def upload_csv_file(
    authorization: Optional[str] = Header(None),
    exchange: str = None,
    symbol: str = None,
    timeframe: str = '1m',
    on_conflict: str = 'ignore',
):
    """
    Upload a CSV file directly for candle import.
    Use multipart form data with a 'file' field.
    """
    from fastapi import UploadFile, File, Form
    # This endpoint is defined but needs FastAPI's File/Form injection
    # For now, use the /upload-csv endpoint with CSV content as string
    return JSONResponse({
        'message': 'Use POST /candles/upload-csv with csv_content field instead, or use the file upload form in the dashboard.'
    }, status_code=200)

