from datetime import datetime
from sqlalchemy import ForeignKey
from sqlalchemy.orm import relationship
from flask_sqlalchemy import SQLAlchemy

# Create a global SQLAlchemy instance to avoid circular imports
db = SQLAlchemy()

class Product(db.Model):
    __tablename__ = 'products'

    id = db.Column(db.Integer, primary_key=True)
    asin = db.Column(db.String(10), unique=True, nullable=False)
    title = db.Column(db.String(255), nullable=False)
    marketplace = db.Column(db.String(2), default='US')
    notes = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    snapshots = relationship('Snapshot', backref='product', lazy=True)

    def __repr__(self):
        return f'<Product {self.asin}>'


class Snapshot(db.Model):
    __tablename__ = 'snapshots'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, ForeignKey('products.id'), nullable=False)
    ts = db.Column(db.DateTime, default=datetime.utcnow)
    price = db.Column(db.Float)
    reviews = db.Column(db.Integer)
    bsr = db.Column(db.Integer)  # Best Sellers Rank
    est_daily_sales = db.Column(db.Float)
    est_monthly_sales = db.Column(db.Float)
    buybox_seller = db.Column(db.String(100))
    stock_estimate = db.Column(db.Integer)

    def __repr__(self):
        return f'<Snapshot {self.id} for {self.product_id}>'
    
    def to_dict(self):
        return {
            'id': self.id,
            'ts': self.ts.isoformat(),
            'price': self.price,
            'reviews': self.reviews,
            'bsr': self.bsr,
            'est_daily': self.est_daily_sales,
            'est_monthly': self.est_monthly_sales
        }
