"""Tests for application configuration."""

from app.config import Config, DevelopmentConfig, ProductionConfig, TestingConfig


def test_testing_config():
    assert TestingConfig.TESTING is True
    assert "mongomock" in TestingConfig.MONGO_URI
    assert TestingConfig.SECRET_KEY == "test-secret-key"


def test_development_config():
    assert DevelopmentConfig.DEBUG is True


def test_production_config():
    assert ProductionConfig.DEBUG is False


def test_config_defaults():
    assert Config.SEGMENT_CACHE_TTL_HOURS == 168
    assert "27017" in Config.MONGO_URI


def test_app_creates_with_testing_config(app):
    """App should start successfully with TestingConfig."""
    assert app.config["TESTING"] is True
    assert app.config["SECRET_KEY"] == "test-secret-key"
