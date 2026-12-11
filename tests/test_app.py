import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


class ApplicationTests(unittest.IsolatedAsyncioTestCase):
    async def test_application_serves_health_without_external_services(self):
        settings = Settings(_env_file=None, environment="test", app_name="Test Shopping")
        transport = ASGITransport(app=create_app(settings))
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get("/health")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"status": "ok"})
            schema = await client.get("/openapi.json")
            self.assertEqual(schema.json()["info"]["title"], "Test Shopping")

    def test_environment_overrides_dotenv(self):
        with tempfile.TemporaryDirectory() as directory:
            dotenv = Path(directory) / ".env"
            dotenv.write_text("SHOPPING_APP_NAME=From file\nSHOPPING_ENVIRONMENT=test\n", encoding="utf-8")
            with patch.dict(os.environ, {"SHOPPING_APP_NAME": "From environment"}):
                settings = Settings(_env_file=dotenv)
                self.assertEqual(settings.app_name, "From environment")
                self.assertEqual(settings.environment, "test")

    def test_invalid_configuration_fails_validation(self):
        with self.assertRaises(ValidationError):
            Settings(_env_file=None, environment="unknown")


if __name__ == "__main__":
    unittest.main()
