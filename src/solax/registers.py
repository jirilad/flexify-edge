from enum import Enum, auto
from dataclasses import dataclass
from typing import Dict, Optional
import json
import os
from pathlib import Path
import pandas as pd
import logging

logger = logging.getLogger(__name__)

class DataType(Enum):
    UINT16 = auto()
    INT16 = auto()
    UINT32 = auto()
    INT32 = auto()
    ENUM = auto()

@dataclass
class SolaxRegisterDescriptor:
    """Popis Modbus registru"""
    start: int          # Počáteční adresa registru
    length: int         # Počet registrů (1 pro 16bit, 2 pro 32bit)
    data_type: DataType # Typ dat
    scale: float        # Násobitel pro převod na reálnou hodnotu
    unit: str          # Jednotka měření
    description: str    # Popis hodnoty

    @property
    def startHex(self) -> str:
        """Vrátí hexadecimální reprezentaci počáteční adresy"""
        return f"0x{self.start:04X}"

    def __str__(self) -> str:
        """Čitelná reprezentace deskriptoru"""
        return f"{self.description} (addr={self.startHex}, {self.unit}, scale={self.scale})"


def load_register_map(model: str = "X3") -> Dict[str, SolaxRegisterDescriptor]:
    """Načte mapu registrů z Excel souboru pro daný model střídače"""
    maps_dir = Path("./modbus-maps")
    excel_file = maps_dir / f"Solax-{model}HybridG4_MODBUS-Map.xlsx"
    
    if not excel_file.exists():
        raise FileNotFoundError(f"Excel soubor s mapou registrů {excel_file} neexistuje")
            
    try:
        # Načtení Excel souboru
        df = pd.read_excel(
            excel_file,
            sheet_name="ReadInputRegister_0x04",
            engine="openpyxl"
        )
        
        registers = {}
        
        for _, row in df.iterrows():
            try:
                # Přeskočíme prázdné řádky
                if pd.isna(row['RegDecStart']):
                    continue
                    
                # Vytvoříme název registru z KeyCommon nebo KeyDocumented
                name = str(row.get('KeyCommon', row.get('KeyDocumented', '')))
                if not name:
                    continue
                name = create_register_name(name)
                
                # Určíme typ dat podle DataFormat a Length
                length = int(row.get('Length', 1))
                data_type = determine_data_type(length, str(row['DataFormat']))
                
                # Získáme scale faktor ze Step
                scale = parse_scale(row.get('Step', 1))
                
                registers[name] = SolaxRegisterDescriptor(
                    start=int(row['RegDecStart']),
                    length=length,
                    data_type=data_type,
                    scale=scale,
                    unit=str(row.get('Unit', '')).strip(),
                    description=str(row.get('KeyDocumented', name)).strip()
                )
                
            except (KeyError, ValueError) as e:
                logger.error(f"Chyba při načítání řádku {row.get('KeyDocumented', '?')}: {e}")
                continue
                
        if not registers:
            raise ValueError("Načtená mapa registrů je prázdná")
            
        logger.info(f"Úspěšně načteno {len(registers)} registrů z {excel_file}")
        return registers
        
    except Exception as e:
        logger.error(f"Chyba při načítání mapy registrů: {e}")
        raise

def create_register_name(description: str) -> str:
    """Vytvoří standardizovaný název registru z popisu"""
    # Odstraníme nechtěné znaky a mezery
    name = description.lower().strip()
    name = ''.join(c if c.isalnum() or c in '.-' else '.' for c in name)
    # Odstraníme vícenásobné tečky
    while '..' in name:
        name = name.replace('..', '.')
    return name

def determine_data_type(length: int, data_format: str) -> DataType:
    """Určí typ dat podle délky a formátu dat"""
    data_format = str(data_format).lower()
    
    
    if 'uint16' in data_format:
        return DataType.UINT16
    elif 'int16' in data_format:
        return DataType.INT16
    elif 'uint32' in data_format:
        return DataType.UINT32
    elif 'int32' in data_format:
        return DataType.INT32
    elif 'enum' in data_format:
        return DataType.ENUM
    
    logger.warning(f"Neznám formát {data_format}, používám UINT16")
    
    return DataType.UINT16

def parse_scale(scale_str) -> float:
    """Převede scale/resolution string na číslo"""
    try:
        if pd.isna(scale_str):
            return 1.0
        if isinstance(scale_str, (int, float)):
            return float(scale_str)
        # Pokud je to string, zkusíme ho vyhodnotit
        scale_str = str(scale_str).strip().lower()
        if '/' in scale_str:
            num, den = scale_str.split('/')
            return float(num) / float(den)
        return float(scale_str)
    except:
        logger.warning(f"Nelze parsovat scale '{scale_str}', používám 1.0")
        return 1.0 