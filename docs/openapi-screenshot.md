# OpenAPI Screenshot

This repository includes a generated screenshot of the FastAPI OpenAPI UI:

```text
docs/openapi.png
```

To refresh the screenshot:

1. Start the service:

   ```bash
   docker compose up --build
   ```

2. Open the interactive docs:

   ```text
   http://localhost:8000/docs
   ```

3. Capture a browser screenshot and replace:

   ```text
   docs/openapi.png
   ```

To export the OpenAPI JSON instead:

```bash
python scripts/export_openapi.py
```
