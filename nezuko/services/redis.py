# redis dependencies can be problematic on Python 3.14 (distutils removed)
try:
    import aioredis
except Exception:  # import errors should not break initialization
    aioredis = None

try:
    import redis as sync_redis_lib
except ImportError:
    sync_redis_lib = None

import simplejson as json
import asyncio
import nezuko.helpers as nh
from nezuko.libs.custom_json import NpEncoder
import os
import base64
from nezuko.services.env import ENV_VALUES


async def init_redis():
    if aioredis is None:
        raise ImportError("aioredis is not available in this environment")
    return await aioredis.create_redis_pool(
        address=(ENV_VALUES['REDIS_HOST'], ENV_VALUES['REDIS_PORT']),
        password=ENV_VALUES['REDIS_PASSWORD'] or None,
        db=int(ENV_VALUES.get('REDIS_DB') or 0),
    )


async_redis = None
sync_redis = None
if nh.is_nezuko_project():
    if not nh.is_notebook():
        try:
            async_redis = asyncio.run(init_redis())
        except Exception:
            async_redis = None
        if sync_redis_lib is not None:
            try:
                sync_redis = sync_redis_lib.Redis(
                    host=ENV_VALUES['REDIS_HOST'], port=ENV_VALUES['REDIS_PORT'], db=int(ENV_VALUES.get('REDIS_DB') or 0),
                    password=ENV_VALUES['REDIS_PASSWORD'] if ENV_VALUES['REDIS_PASSWORD'] else None
                )
            except Exception:
                sync_redis = None


def sync_publish(event: str, msg, compression: bool = False):
    if nh.is_unit_testing():
        raise EnvironmentError('sync_publish() should be NOT called during testing. There must be something wrong')

    if compression:
        msg = nh.gzip_compress(msg)
        # Encode the compressed message using Base64
        msg = base64.b64encode(msg).decode('utf-8')

    try:
        sync_redis.publish(
            f"{ENV_VALUES['APP_PORT']}:channel:1", json.dumps({
                'id': os.getpid(),
                'event': f'{nh.app_mode()}.{event}',
                'is_compressed': compression,
                'data': msg
            }, ignore_nan=True, cls=NpEncoder)
        )
    except Exception as e:
        # Log publish errors so we can diagnose Redis outages without crashing the worker
        nh.terminal_debug(f"Redis publish error: {e}")


async def async_publish(event: str, msg, compression: bool = False):
    if nh.is_unit_testing():
        raise EnvironmentError('sync_publish() should be NOT called during testing. There must be something wrong')

    if compression:
        msg = nh.gzip_compress(msg)
        # Encode the compressed message using Base64
        msg = base64.b64encode(msg).decode('utf-8')

    await async_redis.publish(
        f"{ENV_VALUES['APP_PORT']}:channel:1", json.dumps({
            'id': os.getpid(),
            'event': f'{nh.app_mode()}.{event}',
            'is_compressed': compression,
            'data': msg
        }, ignore_nan=True, cls=NpEncoder)
    )


def is_process_active(client_id: str) -> bool:
    if nh.is_unit_testing():
        return False

    return sync_redis.sismember(f"{ENV_VALUES['APP_PORT']}|active-processes", client_id)
