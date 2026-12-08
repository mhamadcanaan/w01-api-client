from unittest.mock import Mock

import pytest
import requests

import weather_client as wc

SAMPLE = {
    "name": "Beirut",
    "main": {"temp": 18.4},
    "weather": [{"description": "clear sky"}],
}


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    # Stop load_dotenv from reading a real .env, and supply a fake key.
    monkeypatch.setattr(wc, "load_dotenv", lambda: None)
    monkeypatch.setenv(wc.API_KEY_ENV, "test-key")


def make_session(status=200, json_data=None, json_exc=None, exc=None):
    session = Mock()
    if exc is not None:
        session.get.side_effect = exc
        return session
    response = Mock()
    response.status_code = status
    if json_exc is not None:
        response.json.side_effect = json_exc
    else:
        response.json.return_value = json_data
    session.get.return_value = response
    return session


def test_success_returns_city_temp_description():
    session = make_session(json_data=SAMPLE)
    result = wc.get_current_weather("Beirut", session=session)

    assert result == {"city": "Beirut", "temp_c": 18.4, "description": "clear sky"}
    _, kwargs = session.get.call_args
    assert kwargs["timeout"] == 10
    assert kwargs["params"] == {"q": "Beirut", "appid": "test-key", "units": "metric"}


def test_404_raises_city_not_found():
    with pytest.raises(wc.CityNotFound):
        wc.get_current_weather("Nowhereville", session=make_session(status=404))


def test_401_raises_auth_error():
    with pytest.raises(wc.AuthError):
        wc.get_current_weather("Beirut", session=make_session(status=401))


def test_500_raises_api_unavailable():
    with pytest.raises(wc.ApiUnavailable):
        wc.get_current_weather("Beirut", session=make_session(status=503))


def test_timeout_raises_api_unavailable():
    session = make_session(exc=requests.exceptions.Timeout())
    with pytest.raises(wc.ApiUnavailable, match="timed out"):
        wc.get_current_weather("Beirut", session=session)


def test_malformed_json_raises_invalid_response():
    session = make_session(json_exc=ValueError("bad json"))
    with pytest.raises(wc.InvalidResponse, match="not valid JSON"):
        wc.get_current_weather("Beirut", session=session)


def test_missing_field_raises_invalid_response():
    session = make_session(json_data={"name": "Beirut", "main": {}})
    with pytest.raises(wc.InvalidResponse):
        wc.get_current_weather("Beirut", session=session)


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv(wc.API_KEY_ENV, raising=False)
    with pytest.raises(wc.MissingApiKey):
        wc.get_current_weather("Beirut", session=make_session(json_data=SAMPLE))
