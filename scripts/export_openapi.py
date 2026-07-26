import json
from pathlib import Path

from app.main import create_app


def main() -> None:
    output_path = Path("docs/openapi.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    app = create_app()
    output_path.write_text(
        json.dumps(app.openapi(), indent=2),
        encoding="utf-8",
    )
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
