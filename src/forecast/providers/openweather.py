import requests
from datetime import datetime, timedelta
import logging
from typing import Dict
from .base import ForecastProvider
from ..models import ForecastResult, DailyForecast, HourlyForecast

logger = logging.getLogger(__name__)

class OpenWeatherProvider(ForecastProvider):
    def __init__(self, api_key: str, lat: float, lon: float, 
                 installed_power_kw: float, panel_tilt: float, 
                 panel_azimuth: float):
        self.api_key = api_key
        self.lat = lat
        self.lon = lon
        self.installed_power = installed_power_kw
        self.panel_tilt = panel_tilt
        self.panel_azimuth = panel_azimuth
        self.base_url = "https://api.openweathermap.org/data/2.5/forecast"

    def name(self) -> str:
        return "OpenWeather"

    def get_forecast(self) -> ForecastResult:
        try:
            params = {
                'lat': self.lat,
                'lon': self.lon,
                'appid': self.api_key,
                'units': 'metric'
            }
            response = requests.get(self.base_url, params=params)
            response.raise_for_status()
            
            data = response.json()
            result = ForecastResult(provider=self.name(), timestamp=datetime.now())
            
            for item in data['list']:
                dt = datetime.fromtimestamp(item['dt'])
                clouds = item['clouds']['all']
                temp = item['main']['temp']
                radiation = self._estimate_radiation(dt, clouds)
                production = self._calculate_production(radiation, temp, clouds)
                
                result.add_forecast(
                    dt=dt,
                    production=production,
                    radiation=radiation,
                    temperature=temp,
                    clouds=clouds
                )
            
            logger.info(f"Předpověď úspěšně získána od {self.name()}")
            return result
            
        except Exception as e:
            logger.error(f"Chyba při získávání předpovědi od {self.name()}: {e}")
            raise

    # ... _estimate_radiation a _calculate_production zůstávají stejné ... 