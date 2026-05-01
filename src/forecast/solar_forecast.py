import requests
from datetime import datetime, timedelta
import logging
from typing import Dict, Optional
import math

logger = logging.getLogger(__name__)

class SolarForecast:
    def __init__(self, api_key: str, lat: float, lon: float, 
                 installed_power_kw: float, panel_tilt: float, 
                 panel_azimuth: float):
        """
        Args:
            api_key: OpenWeatherMap API klíč
            lat: zeměpisná šířka instalace
            lon: zeměpisná délka instalace
            installed_power_kw: instalovaný výkon v kW
            panel_tilt: sklon panelů ve stupních (0 = horizontální)
            panel_azimuth: azimut panelů ve stupních (0 = jih, -90 = východ, 90 = západ)
        """
        self.api_key = api_key
        self.lat = lat
        self.lon = lon
        self.installed_power = installed_power_kw
        self.panel_tilt = panel_tilt
        self.panel_azimuth = panel_azimuth
        self.base_url = "https://api.openweathermap.org/data/2.5/forecast"

    def get_forecast(self) -> Dict[str, Dict[int, float]]:
        """Získá předpověď výroby na aktuální den a následující 2 dny.
        
        Returns:
            Dict[str, Dict[int, float]]: Předpověď ve formátu 
            {'today': {hour: production_kwh, ...},
             'tomorrow': {hour: production_kwh, ...},
             'day_after': {hour: production_kwh, ...}}
        """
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
            forecast = {
                'today': {},
                'tomorrow': {},
                'day_after': {}
            }
            
            today = datetime.now().date()
            tomorrow = today + timedelta(days=1)
            day_after = today + timedelta(days=2)
            
            for item in data['list']:
                dt = datetime.fromtimestamp(item['dt'])
                date = dt.date()
                hour = dt.hour
                
                # Vypočítáme očekávanou výrobu
                clouds = item['clouds']['all']  # procento oblačnosti
                temp = item['main']['temp']     # teplota
                
                if 'solar_radiation' in item:
                    radiation = item['solar_radiation']['value']
                else:
                    # Pokud není k dispozici přímý údaj o záření, odhadneme z oblačnosti
                    radiation = self._estimate_radiation(dt, clouds)
                
                # Vypočítáme výrobu v kWh pro danou hodinu
                production = self._calculate_production(radiation, temp, clouds)
                
                # Přiřadíme do správného dne
                if date == today:
                    forecast['today'][hour] = production
                elif date == tomorrow:
                    forecast['tomorrow'][hour] = production
                elif date == day_after:
                    forecast['day_after'][hour] = production
            
            logger.info(f"Předpověď výroby úspěšně získána")
            return forecast
            
        except requests.RequestException as e:
            logger.error(f"Chyba při získávání předpovědi: {e}")
            return {'today': {}, 'tomorrow': {}, 'day_after': {}}
            
    def _estimate_radiation(self, dt: datetime, clouds: float) -> float:
        """Odhadne sluneční záření podle času a oblačnosti."""
        # Zjednodušený výpočet - v reálu by byl složitější
        hour = dt.hour
        if hour < 6 or hour > 20:  # noc
            return 0
            
        # Maximální záření v poledne
        max_radiation = 1000  # W/m2
        
        # Faktor podle denní doby (sinusová křivka)
        time_factor = math.sin(math.pi * (hour - 6) / 14)
        
        # Faktor oblačnosti (0-100%)
        cloud_factor = 1 - (clouds / 100) * 0.7  # oblačnost snižuje záření až o 70%
        
        return max_radiation * time_factor * cloud_factor
        
    def _calculate_production(self, radiation: float, temp: float, 
                            clouds: float) -> float:
        """Vypočítá očekávanou výrobu v kWh pro danou hodinu."""
        # Základní výpočet - v reálu by byl složitější
        # Účinnost panelů klesá s teplotou
        temp_coef = 1 - max(0, (temp - 25) * 0.004)  # -0.4% na °C nad 25°C
        
        # Výpočet výroby
        production = (radiation * self.installed_power * temp_coef) / 1000  # kWh
        
        return round(production, 2) 