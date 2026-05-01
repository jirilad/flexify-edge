from typing import Optional
from .providers.base import ForecastProvider
from .providers.openweather import OpenWeatherProvider
from .providers.solcast import SolcastProvider
from config import settings

class ForecastProviderFactory:
    @staticmethod
    def create(provider_name: str) -> ForecastProvider:
        """Vytvoří instanci požadovaného poskytovatele předpovědí.
        
        Args:
            provider_name: Název poskytovatele ('openweather', 'solcast', ...)
            
        Returns:
            ForecastProvider: Instance poskytovatele
            
        Raises:
            ValueError: Pokud není poskytovatel podporován
        """
        if provider_name.lower() == 'openweather':
            return OpenWeatherProvider(
                api_key=settings.OPENWEATHER_API_KEY,
                lat=settings.FVE_LAT,
                lon=settings.FVE_LON,
                installed_power_kw=settings.FVE_INSTALLED_POWER,
                panel_tilt=settings.FVE_PANEL_TILT,
                panel_azimuth=settings.FVE_PANEL_AZIMUTH
            )
        elif provider_name.lower() == 'solcast':
            return SolcastProvider(
                api_key=settings.SOLCAST_API_KEY,
                lat=settings.FVE_LAT,
                lon=settings.FVE_LON,
                installed_power_kw=settings.FVE_INSTALLED_POWER
            )
        else:
            raise ValueError(f"Nepodporovaný poskytovatel předpovědi: {provider_name}") 