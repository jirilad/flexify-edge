import requests
from datetime import datetime, timedelta
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class CNBExchangeReader:
    def __init__(self):
        self.api_endpoint = "https://www.cnb.cz/cs/financni-trhy/devizovy-trh/kurzy-devizoveho-trhu/kurzy-devizoveho-trhu/denni_kurz.txt"

    def get_current_rate(self) -> Optional[float]:
        """Získá aktuální kurz EUR/CZK z ČNB.
        
        Returns:
            float: Kurz EUR/CZK nebo None v případě chyby
        """
        try:
            response = requests.get(self.api_endpoint)
            response.raise_for_status()
            
            # ČNB vrací data v textovém formátu, kde:
            # - první řádek je datum
            # - druhý řádek je hlavička
            # - další řádky jsou měny ve formátu: země|měna|množství|kód|kurz
            lines = response.text.splitlines()
            for line in lines[2:]:  # Přeskočíme hlavičku
                parts = line.split('|')
                if parts[3] == 'EUR':  # Hledáme řádek s EUR
                    rate = float(parts[4].replace(',', '.'))
                    logger.info(f"Aktuální kurz EUR/CZK: {rate}")
                    return rate
                    
            logger.error("EUR kurz nebyl nalezen v datech z ČNB")
            return None
            
        except requests.RequestException as e:
            logger.error(f"Chyba při stahování kurzu z ČNB: {e}")
            return None
        except (IndexError, ValueError) as e:
            logger.error(f"Chyba při zpracování dat z ČNB: {e}")
            return None 