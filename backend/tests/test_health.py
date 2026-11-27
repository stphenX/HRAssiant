from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


def make_client(settings: Settings) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def test_health_reports_unconfigured_model_without_secrets(tmp_path):
    client = make_client(Settings(data_dir=tmp_path))
    response = client.get('/api/health')
    assert response.status_code == 200
    body = response.json()
    assert body == {'status': 'ok', 'model_configured': False, 'resume_count': 0}
    assert 'api_key' not in body and 'base_url' not in body


def test_health_reports_fully_configured_model(tmp_path):
    settings = Settings(
        data_dir=tmp_path,
        model_base_url='https://example.test/v1',
        model_api_key='secret',
        model_name='demo-model',
    )
    response = make_client(settings).get('/api/health')
    assert response.status_code == 200
    assert response.json()['model_configured'] is True
    assert 'secret' not in response.text
