import asyncio
import logging
import signal
import sys
import traceback
from solax.reader import SolaxReader
from config import settings
import platform

# Nastavení loggingu
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/solax-reader.log')
    ]
)

logger = logging.getLogger(__name__)

async def shutdown(reader: SolaxReader, signal=None):
    """Korektní ukončení aplikace"""
    if signal:
        logger.info(f"Přijat signál pro ukončení")
    
    try:
        tasks = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        for task in tasks:
            task.cancel()
        
        logger.info(f"Čekám na ukončení {len(tasks)} úloh")
        await asyncio.gather(*tasks, return_exceptions=True)
        
        reader.running = False
        await reader.disconnect()
    except Exception as e:
        logger.error(f"Chyba při shutdown: {str(e)}\n{traceback.format_exc()}")

def handle_signals(sig, frame):
    """Synchronní handler pro Windows"""
    logger.info(f"Přijat signál pro ukončení")
    sys.exit(0)

async def main():
    try:
        logger.info(f"Spouštění Solax čtečky pro {settings.SOLAX_HOST}:{settings.SOLAX_PORT}")
        
        reader = SolaxReader(
            host=settings.SOLAX_HOST,
            port=settings.SOLAX_PORT,
            read_period_ms=settings.READ_PERIOD_MS
        )
        
        # Nastavení zachytávání signálů podle platformy
        if platform.system() == 'Windows':
            signal.signal(signal.SIGINT, handle_signals)
            signal.signal(signal.SIGTERM, handle_signals)
        else:
            loop = asyncio.get_event_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(
                    sig,
                    lambda s=sig: asyncio.create_task(shutdown(reader, sig))
                )
        
        connected = await reader.connect()
        if not connected:
            raise ConnectionError("Nepodařilo se připojit k Modbus serveru")
            
        await reader.run()
        
    except Exception as e:
        logger.error(f"Neočekávaná chyba v main: {str(e)}\n{traceback.format_exc()}")
        raise
    finally:
        await shutdown(reader)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Program ukončen uživatelem")
    except Exception as e:
        logger.error(f"Program ukončen s chybou: {str(e)}\n{traceback.format_exc()}") 