def test_app_imports():
    from app.main import app
    assert app is not None
    paths = {r.path for r in app.routes}
    for expected in ("/v1/health", "/v1/analyze", "/v1/redact",
                     "/v1/redact-json", "/v1/redact-image",
                     "/v1/deanonymize", "/v1/entities", "/v1/policies"):
        assert expected in paths, expected
