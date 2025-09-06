import os
import time
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
# Use absolute local imports to allow running without package context
from models import Product, Snapshot, db
from services.scraper import fetch_product
from services.estimator import estimate_daily_sales, estimate_monthly_sales
from config import AMZ_DOMAIN, REQ_MIN_INTERVAL

# Configuration
MAX_RETRIES = int(os.getenv('MAX_RETRIES', '3'))
RETRY_INTERVAL = int(os.getenv('RETRY_INTERVAL', '60'))  # seconds
SCHEDULER_INTERVAL = int(os.getenv('SCHEDULER_INTERVAL', '300'))  # 5 minutes

scheduler = BackgroundScheduler()
logger = logging.getLogger(__name__)

def scrape_active_products(app=None):
    """Periodically scrape all active products.
    If an app is provided or attached to the scheduler, use its app_context.
    When running in tests with mocked DB, context is optional.
    """

    def _work():
        active_products = Product.query.filter_by(active=True).all()

        for product in active_products:
            try:
                data = fetch_product(product.asin, AMZ_DOMAIN)

                if data:
                    snapshot = Snapshot(
                        product_id=product.id,
                        price=data['price'],
                        reviews=data['reviews'],
                        bsr=data['bsr'],
                        est_daily_sales=estimate_daily_sales(data['bsr']) if data['bsr'] else None,
                        est_monthly_sales=estimate_monthly_sales(data['bsr']) if data['bsr'] else None,
                        buybox_seller=data['buybox_seller']
                    )
                    db.session.add(snapshot)
                    db.session.commit()
                    logger.info("Snapshot inserted by scheduler - asin=%s", product.asin)
                else:
                    logger.warning("Scheduler fetch returned no data - asin=%s", product.asin)

            except Exception as e:
                logger.exception("Scheduler error - asin=%s", product.asin)

            time.sleep(REQ_MIN_INTERVAL)

    if app is not None:
        with app.app_context():
            _work()
    elif hasattr(scheduler, 'app') and scheduler.app is not None:
        with scheduler.app.app_context():
            _work()
    else:
        _work()

def start_scheduler(app):
    """Start the background scheduler."""
    scheduler.app = app
    
    if os.getenv('ENABLE_SCHEDULER', 'true').lower() == 'true':
        scheduler.add_job(
            scrape_active_products,
            trigger=IntervalTrigger(seconds=SCHEDULER_INTERVAL),
            id='scrape_job',
            replace_existing=True
        )
        scheduler.start()
        logger.info("Scheduler started - interval=%ss", SCHEDULER_INTERVAL)
    else:
        logger.info("Scheduler disabled by ENABLE_SCHEDULER=false")

def stop_scheduler():
    """Stop the background scheduler."""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Scheduler stopped")
