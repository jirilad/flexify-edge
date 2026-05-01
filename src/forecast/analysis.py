import pandas as pd
from datetime import datetime, timedelta
import numpy as np
from typing import List, Dict
import matplotlib.pyplot as plt

class ForecastAnalyzer:
    def __init__(self):
        self.measured_data = pd.DataFrame()  # skutečná naměřená data
        self.forecasts: Dict[str, List[ForecastResult]] = {}  # předpovědi podle providera
    
    def add_measured_data(self, data: pd.DataFrame):
        """Přidá skutečná naměřená data"""
        self.measured_data = data
    
    def add_forecast(self, forecast: ForecastResult):
        """Přidá předpověď pro analýzu"""
        if forecast.provider not in self.forecasts:
            self.forecasts[forecast.provider] = []
        self.forecasts[forecast.provider].append(forecast)
    
    def calculate_accuracy(self, start_date: datetime.date, 
                         end_date: datetime.date) -> pd.DataFrame:
        """Vypočítá přesnost předpovědí pro dané období"""
        results = []
        
        for provider, forecasts in self.forecasts.items():
            for forecast in forecasts:
                forecast_data = forecast.data
                # Pouze data v požadovaném období
                mask = (forecast_data.index.date >= start_date) & \
                       (forecast_data.index.date <= end_date)
                forecast_data = forecast_data[mask]
                
                if not forecast_data.empty:
                    # Spojení s naměřenými daty
                    merged = pd.merge(
                        forecast_data,
                        self.measured_data,
                        left_index=True,
                        right_index=True,
                        suffixes=('_pred', '_real')
                    )
                    
                    # Výpočet metrik
                    mape = np.mean(np.abs(
                        (merged['production_kwh_real'] - merged['production_kwh_pred']) / 
                        merged['production_kwh_real']
                    )) * 100
                    
                    rmse = np.sqrt(np.mean(
                        (merged['production_kwh_real'] - merged['production_kwh_pred'])**2
                    ))
                    
                    results.append({
                        'provider': provider,
                        'forecast_made_at': forecast.timestamp,
                        'mape': mape,
                        'rmse': rmse
                    })
        
        return pd.DataFrame(results)
    
    def plot_comparison(self, date: datetime.date):
        """Vykreslí graf porovnání předpovědí s realitou pro daný den"""
        plt.figure(figsize=(12, 6))
        
        # Vykreslení skutečných dat
        real_data = self.measured_data[self.measured_data.index.date == date]
        plt.plot(real_data.index.hour, real_data['production_kwh'], 
                label='Skutečná výroba', linewidth=2)
        
        # Vykreslení předpovědí
        for provider, forecasts in self.forecasts.items():
            for forecast in forecasts:
                pred_data = forecast.get_day_forecast(date)
                plt.plot(pred_data.index.hour, pred_data['production_kwh'], 
                        label=f'Předpověď {provider} ({forecast.timestamp.date()})',
                        linestyle='--')
        
        plt.title(f'Porovnání předpovědí s realitou pro {date}')
        plt.xlabel('Hodina')
        plt.ylabel('Výroba (kWh)')
        plt.legend()
        plt.grid(True)
        plt.show() 