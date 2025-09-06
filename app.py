from flask import Flask, request, jsonify, render_template
import logging
from flask_sqlalchemy import SQLAlchemy
from config import SQLALCHEMY_DATABASE_URI, AMZ_DOMAIN, LOG_LEVEL
from services.estimator import estimate_daily_sales, estimate_monthly_sales
from services.scraper import fetch_product
from services.selection_analyzer import SelectionAnalyzer
from scheduler import start_scheduler
from datetime import datetime, timedelta

# Initialize Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['AMZ_DOMAIN'] = AMZ_DOMAIN

# Logging configuration
logging.basicConfig(level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
                    format='%(asctime)s %(levelname)s %(name)s - %(message)s')
logger = logging.getLogger(__name__)

# Initialize DB
from models import db
db.init_app(app)

# Import models after db initialization to avoid circular imports
from models import Product, Snapshot

# Create tables
with app.app_context():
    db.create_all()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/product/<int:pid>')
def product_detail(pid):
    return render_template('product.html', product_id=pid)

# API Routes
@app.route('/api/products', methods=['GET'])
def list_products():
    """Return products grouped by ASIN with latest snapshot and last 7 days timeseries."""
    products = Product.query.all()

    cutoff = datetime.utcnow() - timedelta(days=7)
    grouped = {}

    for p in products:
        latest = Snapshot.query.filter_by(product_id=p.id).order_by(Snapshot.ts.desc()).first()
        series = (
            Snapshot.query
            .filter(Snapshot.product_id == p.id, Snapshot.ts >= cutoff)
            .order_by(Snapshot.ts.asc())
            .all()
        )

        latest_payload = None
        if latest:
            latest_payload = {
                'title': p.title,
                'price': latest.price,
                'reviews': latest.reviews,
                'bsr': latest.bsr,
                'est_daily_sales': latest.est_daily_sales,
                'ts': latest.ts.isoformat()
            }

        series_payload = [
            {
                'ts': s.ts.isoformat(),
                'price': s.price,
                'reviews': s.reviews,
                'bsr': s.bsr,
                'est_daily_sales': s.est_daily_sales
            }
            for s in series
        ]

        grouped[p.asin] = {
            'id': p.id,
            'asin': p.asin,
            'title': p.title,
            'latest': latest_payload,
            'timeseries_7d': series_payload
        }

    logger.info("List products (grouped) - count=%d", len(grouped))
    return jsonify({'ok': True, 'data': grouped})

@app.route('/api/products', methods=['POST'])
def add_product():
    asin = request.json.get('asin')
    if not asin or len(asin) != 10:
        logger.warning("Add product failed - invalid ASIN: %s", asin)
        return jsonify({'ok': False, 'error': 'Invalid ASIN'}), 400
    
    if Product.query.filter_by(asin=asin).first():
        logger.info("Add product skipped - duplicate ASIN: %s", asin)
        return jsonify({'ok': False, 'error': 'ASIN already exists'}), 409

    product = Product(asin=asin, title=f'Product {asin}')
    db.session.add(product)
    db.session.commit()
    logger.info("Product added - id=%s asin=%s", product.id, asin)
    return jsonify({'ok': True, 'data': {'id': product.id}}), 201

@app.route('/api/products/<int:pid>', methods=['DELETE'])
def delete_product(pid):
    product = Product.query.get_or_404(pid)
    db.session.delete(product)
    db.session.commit()
    logger.info("Product deleted - id=%s asin=%s", product.id, product.asin)
    return jsonify({'ok': True}), 200

@app.route('/api/fetch-now/<int:pid>', methods=['POST'])
def trigger_fetch(pid):
    product = Product.query.get_or_404(pid)
    try:
        data = fetch_product(product.asin, app.config['AMZ_DOMAIN'])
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
            logger.info("Snapshot inserted - product_id=%s", product.id)
            return jsonify({'ok': True, 'data': snapshot.to_dict()}), 200
        logger.warning("Fetch-now returned no data - asin=%s", product.asin)
        return jsonify({'ok': False, 'error': 'Failed to fetch'}), 500
    except Exception as e:
        logger.exception("Fetch-now failed - asin=%s", product.asin)
        return jsonify({'ok': False, 'error': str(e)}), 500

@app.route('/api/products/<int:pid>/chart-data')
def get_chart_data(pid):
    product = Product.query.get_or_404(pid)
    snapshots = Snapshot.query.filter_by(product_id=pid)\
        .order_by(Snapshot.ts.desc())\
        .limit(30)\
        .all()
    latest = Snapshot.query.filter_by(product_id=pid).order_by(Snapshot.ts.desc()).first()
    payload = {
        'timestamps': [s.ts.isoformat() for s in snapshots],
        'price': [s.price for s in snapshots],
        'reviews': [s.reviews for s in snapshots],
        'bsr': [s.bsr for s in snapshots],
        'est_daily': [s.est_daily_sales for s in snapshots],
        'meta': {
            'id': product.id,
            'asin': product.asin,
            'title': product.title,
            'latest': {
                'price': latest.price if latest else None,
                'reviews': latest.reviews if latest else None,
                'bsr': latest.bsr if latest else None,
                'est_daily_sales': latest.est_daily_sales if latest else None,
                'ts': latest.ts.isoformat() if latest else None
            }
        }
    }
    logger.debug("Chart data requested - product_id=%s points=%d", pid, len(payload['timestamps']))
    return jsonify({'ok': True, 'data': payload})

@app.route('/api/products/<int:pid>/analysis')
def get_product_analysis(pid):
    """获取产品选品分析"""
    product = Product.query.get_or_404(pid)
    snapshots = Snapshot.query.filter_by(product_id=pid).order_by(Snapshot.ts.asc()).all()
    
    analyzer = SelectionAnalyzer()
    analysis = analyzer.calculate_opportunity_score(snapshots)
    
    return jsonify({
        'ok': True,
        'data': {
            'product': {
                'id': product.id,
                'asin': product.asin,
                'title': product.title
            },
            'analysis': analysis,
            'snapshot_count': len(snapshots)
        }
    })

@app.route('/healthz')
def health_check():
    """Health check endpoint."""
    return jsonify({'ok': True})

# Error handlers
@app.errorhandler(404)
def handle_404(_):
    logger.warning("404 Not Found: %s", request.path)
    if request.path.startswith('/api/'):
        return jsonify({'ok': False, 'error': 'Not Found'}), 404
    return render_template('base.html'), 404

@app.errorhandler(500)
def handle_500(e):
    logger.exception("500 Internal Server Error: %s", str(e))
    if request.path.startswith('/api/'):
        return jsonify({'ok': False, 'error': 'Internal Server Error'}), 500
    return render_template('base.html'), 500

# CLI Commands
@app.cli.command('seed')
def seed():
    example_products = [
        Product(asin='B08N5KWB9H', title='Example Product 1'),
        Product(asin='B08N5L1W9D', title='Example Product 2')
    ]
    db.session.add_all(example_products)
    db.session.commit()
    print('Added 2 example products.')

if __name__ == '__main__':
    # Start scheduler
    start_scheduler(app)
    
    try:
        # Disable reloader so the process stays attached; bind explicitly
        app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        from scheduler import stop_scheduler
        stop_scheduler()
