# OpenAPI Screenshot

This repository keeps generated screenshots out of version control by default.

To capture the OpenAPI UI:

1. Start the service:

   ```bash
   docker compose up --build
   ```

2. Open the interactive docs:

   ```text
   http://localhost:8000/docs
   ```

3. Capture a browser screenshot and save it as:

   ```text
   docs/openapi.png
   ```

To export the OpenAPI JSON instead:

```bash
python scripts/export_openapi.py
```
