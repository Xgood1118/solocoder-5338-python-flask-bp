import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    PORT = int(os.environ.get('PORT', 5500))
    DEBUG = os.environ.get('FLASK_DEBUG', '1').lower() in ('1', 'true', 'yes')
    TESTING = False

    SERVER_NAME = os.environ.get('SERVER_NAME', None)

    DEPRECATION_DAYS = 180
    BLUEPRINT_RENAME_REDIRECT_DAYS = 30

    RATE_LIMIT_COMMON_PER_MINUTE = 30

    QUOTA_USER_PER_MONTH = 1000
    QUOTA_ORDER_PER_MONTH = 500
    QUOTA_ADMIN_PER_MONTH = None

    SLOW_REQUEST_THRESHOLD_MS = 500

    ADMIN_TOKEN = os.environ.get('ADMIN_TOKEN', 'admin-token-123')

    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    DEBUG = True


config_by_name = {
    'dev': DevelopmentConfig,
    'prod': ProductionConfig,
    'test': TestingConfig,
    'default': DevelopmentConfig,
}
