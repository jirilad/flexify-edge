from .base import ForecastProvider
from ..models import ForecastResult, DailyForecast, HourlyForecast
import requests
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class SolcastProvider(ForecastProvider):
    def __init__(self, api_key: str, lat: float, lon: float, 
                 installed_power_kw: float):
        self.api_key = api_key
        self.lat = lat
        self.lon = lon
        self.installed_power = installed_power_kw
        self.base_url = "https://api.solcast.com.au/radiation/forecasts"

    def name(self) -> str:
        return "Solcast"

    def get_forecast(self) -> ForecastResult:
        # Implementace pro Solcast API
        # Podobná struktura jako OpenWeather, ale s jiným zpracováním API
        pass 