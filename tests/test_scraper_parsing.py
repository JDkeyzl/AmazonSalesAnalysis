import pytest
import sys
import os
from pathlib import Path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.scraper import parse_product

@pytest.fixture
def sample_html():
    """Load sample product HTML from fixture."""
    fixture_path = Path(__file__).parent / "../fixtures/html/sample_product.html"
    return fixture_path.read_text(encoding='utf-8')

def test_parse_product_title(sample_html):
    """Test title extraction."""
    result = parse_product(sample_html)
    assert result["title"] == "Example Product Title"

def test_parse_product_price(sample_html):
    """Test price parsing."""
    result = parse_product(sample_html)
    assert result["price"] == 29.99

def test_parse_product_reviews(sample_html):
    """Test review count extraction."""
    result = parse_product(sample_html)
    assert result["reviews"] == 1250

def test_parse_product_bsr(sample_html):
    """Test BSR extraction."""
    result = parse_product(sample_html)
    assert result["bsr"] == 1234

def test_parse_product_buybox(sample_html):
    """Test buybox seller extraction."""
    result = parse_product(sample_html)
    assert "Amazon" in result["buybox_seller"]

def test_parse_missing_fields():
    """Test graceful handling of missing fields."""
    result = parse_product("<html><body>No product here</body></html>")
    assert result["title"] is None
    assert result["price"] is None
