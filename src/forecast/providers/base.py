from abc import ABC, abstractmethod
from ..models import ForecastResult
from typing import Optional

class ForecastProvider(ABC):
    """Abstraktní třída pro poskytovatele předpovědí"""
    
    @abstractmethod
    def get_forecast(self) -> ForecastResult:
        """Získá předpověď výroby.
        
        Returns:
            ForecastResult: Předpověď výroby na následující dny
        """
        pass

    @abstractmethod
    def name(self) -> str:
        """Vrátí název poskytovatele"""
        pass 