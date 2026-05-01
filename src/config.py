from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Pouze nezbytné nastavení pro Solax
    SOLAX_HOST: str
    SOLAX_PORT: int = 502
    READ_PERIOD_MS: int = 1000
    MAX_REGISTERS_PER_REQUEST: int = 100

    class Config:
        env_file = '.env'

settings = Settings() 