# Configuration settings for the Amazon Sales Estimator.
import os

AMZ_DOMAIN = os.getenv('AMZ_DOMAIN', 'https://www.amazon.com')
REQ_MIN_INTERVAL = int(os.getenv('REQ_MIN_INTERVAL', 5))
PROXY_URL = os.getenv('PROXY_URL', '')
SQLALCHEMY_DATABASE_URI = os.getenv('SQLALCHEMY_DATABASE_URI', 'sqlite:///amazon_sales_estimator.db')
SECRET_KEY = os.getenv('SECRET_KEY', 'change-me')
SCHED_CRON = os.getenv('SCHED_CRON', '*/120')
LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')  # INFO by default; set to DEBUG to increase verbosity
