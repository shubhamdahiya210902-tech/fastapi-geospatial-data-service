from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FlightWeatherRecordBase(BaseModel):
    airport_code: str = Field(min_length=3, max_length=8, pattern=r"^[A-Z0-9]+$")
    observed_at: datetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    temperature_c: float = Field(ge=-80, le=60)
    wind_speed_kts: float = Field(ge=0, le=250)
    precipitation_mm: float = Field(ge=0, le=500)
    delay_minutes: int = Field(ge=0, le=1440)
    flight_count: int = Field(ge=0, le=10000)

    @field_validator("airport_code", mode="before")
    @classmethod
    def normalize_airport_code(cls, value: str) -> str:
        return value.strip().upper()


class FlightWeatherRecordCreate(FlightWeatherRecordBase):
    pass


class FlightWeatherRecordRead(FlightWeatherRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_name: str


class NearbyFlightWeatherRecord(FlightWeatherRecordRead):
    distance_km: float


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
