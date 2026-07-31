"""Download and normalize public flight/weather data for local benchmarks.

The script uses public BTS on-time performance ZIP files and Iowa State IEM
ASOS/METAR weather exports. Raw and processed outputs are intentionally written
under ignored data folders so large public datasets are not committed.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from urllib.error import HTTPError
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any


BTS_PREZIP_BASE_URL = "https://transtats.bts.gov/PREZIP"
IEM_ASOS_URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
DEFAULT_AIRPORTS = ("JFK", "LAX", "ORD", "ATL", "DFW", "DEN", "SFO", "SEA")
DATASET_NAME_TEMPLATE = "public_benchmark_bts_iem_{year}_{month:02d}"

AIRPORT_FALLBACKS = {
    "ATL": (33.6367, -84.4281),
    "BOS": (42.3656, -71.0096),
    "DEN": (39.8561, -104.6737),
    "DFW": (32.8998, -97.0403),
    "JFK": (40.6413, -73.7781),
    "LAX": (33.9416, -118.4085),
    "MIA": (25.7959, -80.2870),
    "MSP": (44.8848, -93.2223),
    "ORD": (41.9742, -87.9073),
    "PHX": (33.4342, -112.0116),
    "SEA": (47.4502, -122.3088),
    "SFO": (37.6213, -122.3790),
}


@dataclass
class FlightRecord:
    airport_code: str
    observed_at: datetime
    delay_minutes: int


@dataclass
class WeatherBucket:
    latitude: float
    longitude: float
    temp_sum_c: float = 0.0
    temp_count: int = 0
    wind_sum_kts: float = 0.0
    wind_count: int = 0
    precip_sum_mm: float = 0.0
    precip_count: int = 0

    @property
    def temperature_c(self) -> float:
        return self.temp_sum_c / self.temp_count if self.temp_count else 0.0

    @property
    def wind_speed_kts(self) -> float:
        return self.wind_sum_kts / self.wind_count if self.wind_count else 0.0

    @property
    def precipitation_mm(self) -> float:
        return self.precip_sum_mm if self.precip_count else 0.0


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return start, next_month - timedelta(days=1)


def download_file(url: str, destination: Path, retries: int = 3) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_size > 0:
        print(f"Using existing {destination}")
        return

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "fastapi-geospatial-data-service-benchmark/0.1"},
    )
    print(f"Downloading {url}")
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                destination.write_bytes(response.read())
            break
        except HTTPError as error:
            if error.code != 429 or attempt == retries:
                raise
            wait_seconds = 10 * attempt
            print(f"Rate limited by source, waiting {wait_seconds}s before retry...")
            time.sleep(wait_seconds)
    print(f"Wrote {destination} ({destination.stat().st_size:,} bytes)")


def bts_zip_url(year: int, month: int) -> str:
    filename = (
        "On_Time_Reporting_Carrier_On_Time_Performance_"
        f"1987_present_{year}_{month}.zip"
    )
    return f"{BTS_PREZIP_BASE_URL}/{filename}"


def normalize_header(row: dict[str, str]) -> dict[str, str]:
    return {key.lower().replace("_", ""): value for key, value in row.items()}


def first_value(row: dict[str, str], *names: str) -> str:
    normalized = normalize_header(row)
    for name in names:
        value = normalized.get(name.lower().replace("_", ""))
        if value not in (None, ""):
            return value
    return ""


def parse_float(value: str, default: float = 0.0) -> float:
    value = value.strip()
    if value in {"", "M", "T"}:
        return default
    try:
        number = float(value)
    except ValueError:
        return default
    if math.isnan(number):
        return default
    return number


def parse_departure_hour(value: str) -> int:
    digits = "".join(character for character in value if character.isdigit())
    if not digits:
        return 0
    hour = int(digits.zfill(4)[:2])
    return max(0, min(hour, 23))


def parse_bts_flights(
    zip_path: Path,
    airports: set[str],
    max_rows: int | None,
) -> list[FlightRecord]:
    records: list[FlightRecord] = []
    processed = 0

    with zipfile.ZipFile(zip_path) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_names:
            raise RuntimeError(f"No CSV file found in {zip_path}")

        with archive.open(csv_names[0]) as raw_file:
            text_file = (line.decode("utf-8-sig", errors="replace") for line in raw_file)
            reader = csv.DictReader(text_file)
            for row in reader:
                airport = first_value(row, "Origin", "OriginAirport")
                if airport not in airports:
                    continue

                flight_date_raw = first_value(row, "FlightDate", "FL_DATE")
                if not flight_date_raw:
                    continue

                cancelled = parse_float(first_value(row, "Cancelled"), default=0.0)
                if cancelled >= 1:
                    continue

                flight_day = datetime.fromisoformat(flight_date_raw).date()
                departure_hour = parse_departure_hour(
                    first_value(row, "CRSDepTime", "DepTime")
                )
                observed_at = datetime(
                    flight_day.year,
                    flight_day.month,
                    flight_day.day,
                    departure_hour,
                    tzinfo=timezone.utc,
                )

                dep_delay = parse_float(first_value(row, "DepDelay"), default=0.0)
                arr_delay = parse_float(first_value(row, "ArrDelay"), default=dep_delay)
                delay_minutes = max(0.0, dep_delay, arr_delay)

                records.append(
                    FlightRecord(
                        airport_code=airport,
                        observed_at=observed_at,
                        delay_minutes=round(delay_minutes),
                    )
                )
                processed += 1
                if max_rows and processed >= max_rows:
                    break

    print(f"Parsed {processed:,} BTS flight rows into {len(records):,} records")
    return records


def iem_weather_url(airport: str, start_date: date, end_date: date) -> str:
    query = urllib.parse.urlencode(
        {
            "station": airport,
            "data": ["tmpf", "sknt", "p01i"],
            "year1": start_date.year,
            "month1": start_date.month,
            "day1": start_date.day,
            "year2": end_date.year,
            "month2": end_date.month,
            "day2": end_date.day,
            "tz": "Etc/UTC",
            "format": "onlycomma",
            "latlon": "yes",
            "elev": "no",
            "missing": "M",
            "trace": "T",
            "direct": "no",
            "report_type": ["1", "2"],
        },
        doseq=True,
    )
    return f"{IEM_ASOS_URL}?{query}"


def download_iem_weather(
    airports: set[str],
    start_date: date,
    end_date: date,
    raw_dir: Path,
) -> list[Path]:
    paths: list[Path] = []
    for airport in sorted(airports):
        url = iem_weather_url(airport, start_date, end_date)
        destination = raw_dir / f"iem_asos_{airport}_{start_date}_{end_date}.csv"
        download_file(url, destination)
        time.sleep(2)
        paths.append(destination)
    return paths


def parse_iem_weather(paths: list[Path]) -> dict[tuple[str, datetime], WeatherBucket]:
    buckets: dict[tuple[str, datetime], WeatherBucket] = {}
    for path in paths:
        with path.open(newline="", encoding="utf-8") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                airport = row["station"].strip().upper()
                valid = row["valid"].strip()
                if not valid:
                    continue

                observed_at = datetime.strptime(valid, "%Y-%m-%d %H:%M").replace(
                    minute=0,
                    second=0,
                    microsecond=0,
                    tzinfo=timezone.utc,
                )
                latitude = parse_float(row.get("lat", ""), AIRPORT_FALLBACKS[airport][0])
                longitude = parse_float(row.get("lon", ""), AIRPORT_FALLBACKS[airport][1])
                key = (airport, observed_at)
                bucket = buckets.setdefault(
                    key,
                    WeatherBucket(latitude=latitude, longitude=longitude),
                )

                temp_f = parse_float(row.get("tmpf", ""), default=math.nan)
                if not math.isnan(temp_f):
                    bucket.temp_sum_c += (temp_f - 32.0) * 5.0 / 9.0
                    bucket.temp_count += 1

                wind_kts = parse_float(row.get("sknt", ""), default=math.nan)
                if not math.isnan(wind_kts):
                    bucket.wind_sum_kts += wind_kts
                    bucket.wind_count += 1

                precip_inches = parse_float(row.get("p01i", ""), default=math.nan)
                if not math.isnan(precip_inches):
                    bucket.precip_sum_mm += precip_inches * 25.4
                    bucket.precip_count += 1

    print(f"Parsed IEM weather into {len(buckets):,} hourly buckets")
    return buckets


def write_processed_dataset(
    flight_records: list[FlightRecord],
    weather_buckets: dict[tuple[str, datetime], WeatherBucket],
    output_path: Path,
) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "airport_code",
        "observed_at",
        "latitude",
        "longitude",
        "temperature_c",
        "wind_speed_kts",
        "precipitation_mm",
        "delay_minutes",
        "flight_count",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        row_count = 0
        for flight in sorted(
            flight_records,
            key=lambda record: (record.airport_code, record.observed_at),
        ):
            airport = flight.airport_code
            observed_at = flight.observed_at
            fallback_lat, fallback_lon = AIRPORT_FALLBACKS[airport]
            weather = weather_buckets.get(
                (airport, observed_at),
                WeatherBucket(latitude=fallback_lat, longitude=fallback_lon),
            )
            writer.writerow(
                {
                    "airport_code": airport,
                    "observed_at": observed_at.isoformat(),
                    "latitude": round(weather.latitude, 4),
                    "longitude": round(weather.longitude, 4),
                    "temperature_c": round(weather.temperature_c, 2),
                    "wind_speed_kts": round(weather.wind_speed_kts, 2),
                    "precipitation_mm": round(weather.precipitation_mm, 2),
                    "delay_minutes": flight.delay_minutes,
                    "flight_count": 1,
                }
            )
            row_count += 1

    print(f"Wrote {row_count:,} processed benchmark rows to {output_path}")
    return row_count


def write_metadata(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote metadata to {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--month", type=int, default=1)
    parser.add_argument("--airports", default=",".join(DEFAULT_AIRPORTS))
    parser.add_argument("--max-flight-rows", type=int, default=250_000)
    args = parser.parse_args()

    airports = {airport.strip().upper() for airport in args.airports.split(",")}
    unknown_airports = airports - set(AIRPORT_FALLBACKS)
    if unknown_airports:
        raise ValueError(f"Missing fallback coordinates for {sorted(unknown_airports)}")

    root = repo_root()
    start_date, end_date = month_bounds(args.year, args.month)
    dataset_name = DATASET_NAME_TEMPLATE.format(year=args.year, month=args.month)
    raw_dir = root / "data" / "raw" / dataset_name
    processed_dir = root / "data" / "processed"

    bts_url = bts_zip_url(args.year, args.month)
    bts_zip_path = raw_dir / Path(urllib.parse.urlparse(bts_url).path).name
    download_file(bts_url, bts_zip_path)
    weather_paths = download_iem_weather(airports, start_date, end_date, raw_dir)

    flight_records = parse_bts_flights(bts_zip_path, airports, args.max_flight_rows)
    weather_buckets = parse_iem_weather(weather_paths)

    output_path = processed_dir / f"{dataset_name}.csv"
    row_count = write_processed_dataset(flight_records, weather_buckets, output_path)
    write_metadata(
        processed_dir / f"{dataset_name}.json",
        {
            "dataset_name": dataset_name,
            "year": args.year,
            "month": args.month,
            "airports": sorted(airports),
            "row_count": row_count,
            "max_flight_rows": args.max_flight_rows,
            "processed_csv": str(output_path),
            "sources": {
                "bts_on_time_zip": bts_url,
                "iem_asos_base": IEM_ASOS_URL,
            },
        },
    )


if __name__ == "__main__":
    main()
