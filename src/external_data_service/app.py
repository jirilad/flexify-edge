from fastapi import FastAPI, HTTPException
from fastapi_cache import FastAPICache
from fastapi_cache.backends.redis import RedisBackend
from fastapi_cache.decorator import cache
from redis import Redis
from datetime import datetime, timedelta
import logging

from forecast.factory import ForecastProviderFactory
from ote.price_reader import OTEPriceReader
from cnb.exchange_reader import CNBExchangeReader

app = FastAPI()
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup():
    redis = Redis(host='localhost', port=6379)
    FastAPICache.init(RedisBackend(redis), prefix="fastapi-cache")

@app.get("/api/v1/forecast/{provider}")
@cache(expire=3600)  # Cache na 1 hodinu
async def get_forecast(provider: str):
    """Získá předpověď výroby od zvoleného poskytovatele"""
    try:
        forecast_provider = ForecastProviderFactory.create(provider)
        result = forecast_provider.get_forecast()
        return result.data.to_dict()
    except Exception as e:
        logger.error(f"Chyba při získávání předpovědi: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/prices/ote")
@cache(expire=3600)
async def get_ote_prices():
    """Získá ceny z OTE"""
    try:
        ote_reader = OTEPriceReader()
        prices = ote_reader.get_tomorrow_prices()
        return prices
    except Exception as e:
        logger.error(f"Chyba při získávání cen OTE: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/exchange/eur")
@cache(expire=3600)
async def get_eur_rate():
    """Získá kurz EUR/CZK"""
    try:
        cnb_reader = CNBExchangeReader()
        rate = cnb_reader.get_current_rate()
        return {"rate": rate, "timestamp": datetime.now().isoformat()}
    except Exception as e:
        logger.error(f"Chyba při získávání kurzu: {e}")
        raise HTTPException(status_code=500, detail=str(e)) 