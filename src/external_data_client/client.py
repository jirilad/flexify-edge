import requests
from datetime import datetime
import pandas as pd
from typing import Optional, Dict
import logging

logger = logging.getLogger(__name__)

class ExternalDataClient:
    def __init__(self, base_url: str, local_cache_path: Optional[str] = None):
        """
        Args:
            base_url: URL centrální služby nebo 'local' pro přímé získávání dat
            local_cache_path: Cesta pro lokální cache dat
        """
        self.base_url = base_url
        self.local_cache_path = local_cache_path
        self.session = requests.Session()
        
        if base_url == 'local':
            # Import provideru pouze pokud používáme přímé získávání dat
            from forecast.factory import ForecastProviderFactory
            from ote.price_reader import OTEPriceReader
            from cnb.exchange_reader import CNBExchangeReader
            self.forecast_factory = ForecastProviderFactory()
            self.ote_reader = OTEPriceReader()
            self.cnb_reader = CNBExchangeReader()

    async def get_forecast(self, provider: str) -> pd.DataFrame:
        """Získá předpověď výroby"""
        try:
            if self.base_url == 'local':
                forecast_provider = self.forecast_factory.create(provider)
                result = forecast_provider.get_forecast()
                return result.data
            else:
                response = self.session.get(f"{self.base_url}/api/v1/forecast/{provider}")
                response.raise_for_status()
                return pd.DataFrame.from_dict(response.json())
        except Exception as e:
            logger.error(f"Chyba při získávání předpovědi: {e}")
            if self.local_cache_path:
                return self._load_from_cache('forecast')
            raise

    async def get_ote_prices(self) -> Dict[int, float]:
        """Získá ceny z OTE"""
        try:
            if self.base_url == 'local':
                return self.ote_reader.get_tomorrow_prices()
            else:
                response = self.session.get(f"{self.base_url}/api/v1/prices/ote")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Chyba při získávání cen OTE: {e}")
            if self.local_cache_path:
                return self._load_from_cache('prices')
            raise

    def _load_from_cache(self, data_type: str):
        """Načte data z lokální cache"""
        try:
            if data_type == 'forecast':
                return pd.read_csv(f"{self.local_cache_path}/forecast_cache.csv")
            elif data_type == 'prices':
                return pd.read_csv(f"{self.local_cache_path}/prices_cache.csv")
        except Exception as e:
            logger.error(f"Chyba při načítání z cache: {e}")
            return None 