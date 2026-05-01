import requests
from datetime import datetime, timedelta
import logging
from typing import Optional
from cnb.exchange_reader import CNBExchangeReader

logger = logging.getLogger(__name__)

class OTEPriceReader:
    def __init__(self):
        self.base_url = "https://www.ote-cr.cz/cs/kratkodobe-trhy/elektrina/denni-trh"
        self.api_endpoint = "https://www.ote-cr.cz/pubweb/attachments/03_01_DT_{date}.json"
        self.exchange_reader = CNBExchangeReader()

    def get_tomorrow_prices(self) -> dict:
        """Získá ceny elektřiny na následující den z OTE.
        
        Returns:
            dict: Slovník s cenami pro každou hodinu následujícího dne
                 ve formátu {hour: price_czk_per_mwh}
        """
        # Nejdřív získáme kurz
        exchange_rate = self.exchange_reader.get_current_rate()
        if not exchange_rate:
            logger.error("Nelze získat kurz EUR/CZK, vracím prázdný výsledek")
            return {}

        tomorrow = datetime.now().date() + timedelta(days=1)
        date_str = tomorrow.strftime("%Y%m%d")
        
        try:
            response = requests.get(self.api_endpoint.format(date=date_str))
            response.raise_for_status()
            
            data = response.json()
            prices = {}
            
            # Zpracování dat z JSON odpovědi
            for hour_data in data['data']:
                hour = int(hour_data['hour'])
                price_eur = float(hour_data['price'])
                # Převedeme cenu z EUR na CZK
                price_czk = price_eur * exchange_rate
                prices[hour] = price_czk
                
            logger.info(f"Úspěšně staženy ceny pro {tomorrow} (kurz: {exchange_rate} CZK/EUR)")
            return prices
            
        except requests.RequestException as e:
            logger.error(f"Chyba při stahování cen z OTE: {e}")
            return {}
        except (KeyError, ValueError) as e:
            logger.error(f"Chyba při zpracování dat z OTE: {e}")
            return {} 