"""create flight weather records

Revision ID: 202607270001
Revises:
Create Date: 2026-07-27 00:30:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "202607270001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "flight_weather_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dataset_name", sa.String(length=80), nullable=False),
        sa.Column("airport_code", sa.String(length=8), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("wind_speed_kts", sa.Float(), nullable=False),
        sa.Column("precipitation_mm", sa.Float(), nullable=False),
        sa.Column("delay_minutes", sa.Integer(), nullable=False),
        sa.Column("flight_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_flight_weather_records_airport_code",
        "flight_weather_records",
        ["airport_code"],
    )
    op.create_index(
        "ix_flight_weather_records_dataset_name",
        "flight_weather_records",
        ["dataset_name"],
    )
    op.create_index(
        "ix_flight_weather_records_id",
        "flight_weather_records",
        ["id"],
    )
    op.create_index(
        "ix_flight_weather_records_observed_at",
        "flight_weather_records",
        ["observed_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_flight_weather_records_observed_at", "flight_weather_records")
    op.drop_index("ix_flight_weather_records_id", "flight_weather_records")
    op.drop_index("ix_flight_weather_records_dataset_name", "flight_weather_records")
    op.drop_index("ix_flight_weather_records_airport_code", "flight_weather_records")
    op.drop_table("flight_weather_records")
