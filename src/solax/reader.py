from dataclasses import dataclass
from datetime import datetime
import asyncio
import logging
from typing import Dict, Optional, List
from pymodbus.client.tcp import ModbusTcpClient
from pymodbus.payload import BinaryPayloadDecoder
from pymodbus.constants import Endian
from pymodbus.exceptions import ModbusException, ConnectionException
import json
import time
import struct

from .registers import SolaxRegisterDescriptor, DataType, load_register_map

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MAX_REGISTERS_PER_REQUEST = 100  # Konzervativní limit pro Modbus TCP

@dataclass
class RegisterRange:
    start: int
    count: int

@dataclass
class SolaxValue:
    timestamp: datetime
    raw_value: float    # Původní hodnota před scale
    value: float        # Hodnota po aplikaci scale
    unit: str
    descriptor: SolaxRegisterDescriptor

class SolaxReader:
    def __init__(self, host: str, port: int = 502, read_period_ms: int = 1000, model: str = "X3"):
        """
        Inicializace čtečky Solax
        :param host: IP adresa střídače
        :param port: Port Modbus TCP (výchozí 502)
        :param read_period_ms: Perioda čtení v milisekundách
        :param model: Model střídače (pro načtení správné mapy registrů)
        """
        self.host = host
        self.port = port
        self.read_period_ms = read_period_ms
        self.client = None
        self.connected = False
        self.running = False  # Flag pro kontrolu běhu
        self.last_values: Dict[str, SolaxValue] = {}
        
        # Načtení mapy registrů pro daný model
        self.registers = load_register_map(model)
        self.register_ranges = self._calculate_register_ranges()

    def _calculate_register_ranges(self) -> List[RegisterRange]:
        """Rozdělí registry do skupin pro efektivní načítání"""
        ranges = []
        registers = sorted(
            [(d.start, d.start + d.length) for d in self.registers.values()],
            key=lambda x: x[0]
        )
        
        if not registers:
            return ranges

        current_start = registers[0][0]
        current_end = registers[0][1]

        for start, end in registers[1:]:
            # Pokud je mezera mezi registry větší než 10 nebo by byl překročen limit,
            # vytvoříme nový rozsah
            if (start - current_end > 10) or \
               (start - current_start > MAX_REGISTERS_PER_REQUEST):
                ranges.append(RegisterRange(
                    start=current_start,
                    count=current_end - current_start
                ))
                current_start = start
                current_end = end
            else:
                current_end = max(current_end, end)

        ranges.append(RegisterRange(
            start=current_start,
            count=current_end - current_start
        ))

        logger.info(f"Rozdělení registrů do {len(ranges)} skupin:")
        for i, r in enumerate(ranges):
            logger.info(f"Skupina {i+1}: start={r.start}, count={r.count}")
        
        return ranges

    async def __aenter__(self):
        """Async context manager entry"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        await self.disconnect()

    async def reset_connection(self):
        """Reset připojení"""
        logger.info("Resetování připojení...")
        await self.disconnect()
        await asyncio.sleep(1)  # Počkáme před novým připojením
        return await self.connect()

    async def connect(self) -> bool:
        """Připojení k Modbus serveru"""
        try:
            if self.client:
                self.client.close()
                self.client = None
            
            logger.info(f"Připojování k Modbus serveru {self.host}:{self.port}")
            self.client = ModbusTcpClient(
                host=self.host,
                port=self.port,
                timeout=5,
                retries=0  # Vypneme retries, budeme je řešit na naší úrovni
            )
            
            self.connected = self.client.connect()
            if self.connected:
                logger.info("Úspěšně připojeno k Modbus serveru")
                return True
            else:
                logger.error("Nepodařilo se připojit k Modbus serveru")
                self.client = None
                self.connected = False
                return False
                
        except Exception as e:
            logger.error(f"Chyba při připojování: {e}")
            self.client = None
            self.connected = False
            return False

    async def disconnect(self):
        """Odpojení od Modbus serveru"""
        try:
            if self.client:
                try:
                    self.client.close()
                except:
                    pass
                self.client = None
            self.connected = False
            logger.info("Odpojeno od Modbus serveru")
        except Exception as e:
            logger.error(f"Chyba při odpojování: {e}")

    async def force_reconnect(self):
        """Vynucený reset spojení s čekáním"""
        logger.info("Vynucený reset spojení...")
        
        # 1. Explicitní ukončení
        await self.disconnect()
        
        # 2. Delší čekání pro timeout na straně invertoru
        await asyncio.sleep(30)  # 30 sekund by mělo stačit pro timeout TCP spojení
        
        # 3. Několik pokusů o nové připojení
        for attempt in range(3):
            try:
                # Vytvoření nového klienta s minimálními parametry
                self.client = ModbusTcpClient(
                    host=self.host,
                    port=self.port,
                    timeout=5,
                    retries=0  # Vypneme retries na úrovni klienta
                )
                
                self.connected = self.client.connect()
                if self.connected:
                    logger.info("Úspěšně obnoveno spojení")
                    return True
                    
            except Exception as e:
                logger.error(f"Pokus {attempt + 1}/3 o obnovení spojení selhal: {e}")
                self.client = None
                self.connected = False
                
            await asyncio.sleep(5)  # 5 sekund mezi pokusy
            
        return False

    async def try_reset_device(self) -> bool:
        """Pokusí se resetovat komunikaci s invertorem různými způsoby"""
        logger.info("Pokus o reset komunikace s invertorem...")
        
        # 1. Zkusíme zapsat nulu do diagnostického registru (často používaný trik)
        try:
            logger.info("Pokus o zápis do diagnostického registru...")
            if self.client:
                result = self.client.write_register(0x0000, 0x0000)
                if not result.isError():
                    await asyncio.sleep(2)
                    return True
        except:
            pass

        # 2. Zkusíme přepnout slave ID
        try:
            logger.info("Pokus o změnu Slave ID...")
            if self.client:
                self.client.close()
            await asyncio.sleep(1)
            
            for slave_id in [1, 2, 3, 255]:  # Zkusíme různá slave ID
                self.client = ModbusTcpClient(
                    host=self.host,
                    port=self.port,
                    timeout=2
                )
                if self.client.connect():
                    result = self.client.read_input_registers(0, 1, slave=slave_id)
                    if result and not result.isError():
                        logger.info(f"Úspěšné čtení se Slave ID {slave_id}")
                        return True
                self.client.close()
                await asyncio.sleep(1)
        except:
            pass

        # 3. Zkusíme jiné funkční kódy
        try:
            logger.info("Pokus o různé funkční kódy...")
            if self.client:
                # Zkusíme holding registry místo input registrů
                result = self.client.read_holding_registers(0, 1)
                if not result.isError():
                    await asyncio.sleep(1)
                    return True
                
                # Zkusíme discrete inputs
                result = self.client.read_discrete_inputs(0, 1)
                if not result.isError():
                    await asyncio.sleep(1)
                    return True
        except:
            pass

        # 4. TCP reset - pokus o připojení na jiný port a zpět
        try:
            logger.info("Pokus o TCP port reset...")
            alt_port = 502 if self.port != 502 else 503
            temp_client = ModbusTcpClient(
                host=self.host,
                port=alt_port,
                timeout=1
            )
            temp_client.connect()
            await asyncio.sleep(1)
            temp_client.close()
            await asyncio.sleep(2)
            return True
        except:
            pass

        return False

    async def read_registers(self, start: int, count: int) -> list:
        """Čtení registrů s error handlingem a retry logikou"""
        max_attempts = 3
        base_delay = 2
        
        for attempt in range(max_attempts):
            try:
                if not self.connected or not self.client:
                    logger.info(f"Pokus {attempt + 1}/{max_attempts}: Obnovuji připojení...")
                    
                    if attempt == max_attempts - 1:  # Poslední pokus
                        # Nejdřív zkusíme probudit invertor
                        if await self.try_wake_inverter():
                            
                            if await self.connect():
                                logger.info("Úspěšný reset komunikace")
                                continue
                        # Pokud probuzení nepomohlo, zkusíme force reconnect
                        if not await self.force_reconnect():
                            continue
                    else:
                        await self.disconnect()
                        await asyncio.sleep(base_delay * (attempt + 1))
                        if not await self.connect():
                            continue

                result = self.client.read_input_registers(
                    address=start,
                    count=count,
                    slave=1
                )
                
                if result is None or result.isError():
                    raise ModbusException(f"Modbus chyba: {result}")
                
                return result.registers
                
            except Exception as e:
                logger.error(f"Pokus {attempt + 1}/{max_attempts}: Chyba při čtení: {e}")
                self.connected = False
                self.client = None
                
                if attempt < max_attempts - 1:
                    await asyncio.sleep(base_delay * (attempt + 1))

        raise Exception(f"Nepodařilo se přečíst registry po {max_attempts} pokusech")

    def extract_value(self, registers: list, descriptor: SolaxRegisterDescriptor, 
                     start_idx: int) -> Optional[float]:
        """Extrakce hodnoty z registrů podle typu"""
        try:
            # Pro 32-bitové hodnoty musíme správně poskládat registry
            if descriptor.length == 2:
                # Solax používá little-endian pro registry (low register first)
                low_register = registers[start_idx]
                high_register = registers[start_idx + 1]
                value = (high_register << 16) | low_register
                
                # Převedeme na signed pokud je to potřeba
                if descriptor.data_type == DataType.INT32:
                    # Pokud je nejvyšší bit 1, je číslo záporné
                    if value & 0x80000000:
                        value = value - 0x100000000
                
                return value
            
            # Pro 16-bitové hodnoty původní logika
            register_value = registers[start_idx]
            
            if descriptor.data_type == DataType.INT16:
                # Převod na signed 16-bit
                if register_value & 0x8000:
                    register_value = register_value - 0x10000
            
            return register_value
            
        except Exception as e:
            logger.error(f"Chyba při extrakci hodnoty: {e}")
            return None

    async def read_data(self) -> Dict[str, SolaxValue]:
        """Přečtení všech registrů po částech s většími pauzami"""
        all_registers = {}
        timestamp = datetime.now()

        for reg_range in self.register_ranges:
            try:
                logger.debug(f"Čtení rozsahu: start={reg_range.start}, count={reg_range.count}")
                
                # Menší dávky registrů
                BATCH_SIZE = 20  # Čteme maximálně 20 registrů najednou
                
                for i in range(0, reg_range.count, BATCH_SIZE):
                    batch_count = min(BATCH_SIZE, reg_range.count - i)
                    batch_start = reg_range.start + i
                    
                    # Čtení menší dávky
                    registers = await self.read_registers(batch_start, batch_count)
                    if registers:
                        all_registers.update({
                            (batch_start + j): value 
                            for j, value in enumerate(registers)
                        })
                    
                    # Důležitá pauza mezi dávkami
                    await asyncio.sleep(0.5)  # 500ms mezi dávkami
                
                # Větší pauza mezi rozsahy
                await asyncio.sleep(1)  # 1s mezi rozsahy
                
            except Exception as e:
                logger.error(f"Chyba při čtení rozsahu {reg_range.start}-{reg_range.start+reg_range.count}: {e}")
                continue  # Pokračujeme dalším rozsahem i když tento selhal

        # Pokud nemáme žádná data, vyhodíme výjimku
        if not all_registers:
            raise Exception("Nepodařilo se přečíst žádná data")

        values = {}
        for name, descriptor in self.registers.items():
            if all(
                (descriptor.start + i) in all_registers 
                for i in range(descriptor.length)
            ):
                registers_slice = [
                    all_registers[descriptor.start + i] 
                    for i in range(descriptor.length)
                ]
                value = self.extract_value(registers_slice, descriptor, 0)
                if value is not None:
                    raw_value = value
                    scaled_value = value * descriptor.scale
                    values[name] = SolaxValue(
                        timestamp=timestamp,
                        raw_value=raw_value,
                        value=scaled_value,
                        unit=descriptor.unit,
                        descriptor=descriptor
                    )

        logger.debug(f"Přečteno {len(values)} hodnot")
        self.last_values = values
        return values

    async def run(self):
        """Hlavní smyčka čtení"""
        logger.info("Spouštění čtení dat")
        self.running = True
        
        try:
            while self.running:
                try:
                    print(f"\nČtení dat v {datetime.now()}")
                    values = await self.read_data()
                    
                    print("\nNaměřené hodnoty:")
                    print("-" * 110)
                    print(f"{'Název':30} {'Adresa HEX':10} {'Adresa DEC':10} {'Raw':>13} {'Scale':>8} {'Hodnota':>11} {'Jednotka':<8} {'Data typ':<17} {'Popis'}")
                    print("-" * 110)
                    
                    # Setřídíme hodnoty podle názvu
                    sorted_values = dict(sorted(values.items()))
                    
                    for name, value in sorted_values.items():
                        desc = value.descriptor
                        raw_value = value.raw_value
                        converted_value = self.getConvertedValue(raw_value, desc)
                        print(f"{name:30} {desc.startHex:10} {desc.start:10} {raw_value:13,.0f} {desc.scale:8.3f} {converted_value:>11} {desc.unit:<8} {desc.data_type:<17} {desc.description}")
                    
                    await asyncio.sleep(self.read_period_ms / 1000)
                    
                except ConnectionException as e:
                    logger.error(f"Chyba připojení: {e}")
                    await self.reset_connection()
                except Exception as e:
                    logger.error(f"Neočekávaná chyba v hlavní smyčce: {e}")
                    await asyncio.sleep(5)
                    
        finally:
            self.running = False
            await self.disconnect() 

    def getConvertedValue(self, raw_value: float, descriptor: SolaxRegisterDescriptor) -> str:
        """Převede hodnotu na string s vhodným počtem desetinných míst podle jednotky"""
        value = raw_value * descriptor.scale
        
        # Definice počtu desetinných míst podle jednotky
        decimals = {
            'V': 0,
            'VAR': 0,
            'W': 0,
            '%': 1,
            'A': 1,
            'C°': 1,
            'Hz': 2,
            'kWh': 0,
        }
        
        # Získáme počet desetinných míst podle jednotky, defaultně 0
        unit = descriptor.unit.strip()
        decimal_places = decimals.get(unit, 0)
        
        # Pro enum hodnoty vždy celé číslo
        if descriptor.data_type == DataType.ENUM:
            decimal_places = 0
            
        # Zaokrouhlíme a naformátujeme s oddělovačem tisíců
        rounded = round(value, decimal_places)
        if decimal_places == 0:
            return f"{rounded:,.0f}"
        else:
            return f"{rounded:,.{decimal_places}f}"

    async def try_wake_inverter(self) -> bool:
        """Pokus o probuzení/reset X3 Gen4 invertoru"""
        logger.info("Pokus o probuzení invertoru...")
        
        try:
            # Seznam příkazů pro reset/probuzení
            commands = [
                (0x0000, 0x0000),  # Reset komunikace
                (0x1A10, 0x0001),  # Wake-up command
                (0x0103, 0x0001),  # Alternativní reset
                (0x0001, 0x0001),  # Další možný reset
            ]
            
            for addr, value in commands:
                try:
                    logger.info(f"Zkouším reset pomocí registru {hex(addr)}")
                    
                    # Nejdřív se ujistíme že jsme připojeni
                    if not self.connected or not self.client:
                        await self.connect()
                        await asyncio.sleep(2)
                    
                    # Pokus o zápis do registru
                    if self.client:
                        result = self.client.write_register(addr, value)
                        if not result.isError():
                            logger.info(f"Úspěšný zápis do registru {hex(addr)}")
                            await asyncio.sleep(5)
                            
                            # Zkusíme přečíst testovací registr
                            test = await self.read_registers(0x0000, 1)
                            if test:
                                logger.info("Komunikace obnovena!")
                                return True
                except Exception as e:
                    logger.warning(f"Selhal pokus o reset přes registr {hex(addr)}: {e}")
                    continue
                
                # Pauza mezi pokusy
                await asyncio.sleep(5)
            
            logger.warning("Všechny pokusy o reset selhaly")
            return False
            
        except Exception as e:
            logger.error(f"Chyba při pokusu o probuzení invertoru: {e}")
            return False 