from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd

@dataclass
class HourlyForecast:
    """Předpověď pro jednu hodinu"""
    datetime: datetime
    production_kwh: float
    radiation_wm2: float
    temperature_c: float
    clouds_percent: float

@dataclass
class DailyForecast:
    """Předpověď pro jeden den"""
    date: datetime
    hourly: Dict[int, HourlyForecast]  # hodina -> předpověď
    total_kwh: float

class ForecastResult:
    """Třída pro práci s předpověďmi"""
    
    def __init__(self, provider: str, timestamp: datetime):
        self.provider = provider
        self.timestamp = timestamp
        self._data = pd.DataFrame(columns=[
            'datetime',           # časová značka předpovědi
            'production_kwh',     # předpovězená výroba
            'radiation_wm2',      # předpovězené sluneční záření
            'temperature_c',      # předpovězená teplota
            'clouds_percent',     # předpovězená oblačnost
            'provider',           # název poskytovatele předpovědi
            'forecast_made_at'    # kdy byla předpověď vytvořena
        ])
        self._data.set_index('datetime', inplace=True)
    
    def add_forecast(self, dt: datetime, production: float, radiation: float,
                    temperature: float, clouds: float):
        """Přidá jeden záznam předpovědi"""
        self._data.loc[dt] = {
            'production_kwh': production,
            'radiation_wm2': radiation,
            'temperature_c': temperature,
            'clouds_percent': clouds,
            'provider': self.provider,
            'forecast_made_at': self.timestamp
        }
    
    @property
    def data(self) -> pd.DataFrame:
        """Vrátí DataFrame s předpovědí"""
        return self._data
    
    def get_day_forecast(self, date: datetime.date) -> pd.DataFrame:
        """Vrátí předpověď pro konkrétní den"""
        return self._data[self._data.index.date == date]
    
    def get_total_day_production(self, date: datetime.date) -> float:
        """Vrátí celkovou předpovídanou produkci pro den"""
        day_data = self.get_day_forecast(date)
        return day_data['production_kwh'].sum()
    
    def to_csv(self, filename: str):
        """Export do CSV"""
        self._data.to_csv(filename)
    
    @classmethod
    def from_csv(cls, filename: str, provider: str) -> 'ForecastResult':
        """Vytvoření instance ze CSV souboru"""
        result = cls(provider=provider, timestamp=datetime.now())
        result._data = pd.read_csv(filename, index_col='datetime', parse_dates=True)
        return result 