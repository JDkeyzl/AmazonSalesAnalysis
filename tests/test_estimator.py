import pytest
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.estimator import estimate_daily_sales, estimate_monthly_sales


def test_estimate_daily_sales_us():
    """Test daily sales estimation for US marketplace with boundary values."""
    # Test all BSR thresholds for US market
    assert estimate_daily_sales(500) == 50.0    # BSR < 1000
    assert estimate_daily_sales(999) == 50.0    # Edge: 1 below 1000
    assert estimate_daily_sales(1000) == 20.0   # Edge: exact 1000
    assert estimate_daily_sales(4999) == 20.0   # Edge: 1 below 5000
    assert estimate_daily_sales(5000) == 5.0    # Edge: exact 5000
    assert estimate_daily_sales(19999) == 5.0   # Edge: 1 below 20000
    assert estimate_daily_sales(20000) == 1.0   # Edge: exact 20000
    assert estimate_daily_sales(49999) == 1.0   # Edge: 1 below 50000
    assert estimate_daily_sales(50000) == 0.3   # Edge: exact 50000
    assert estimate_daily_sales(100000) == 0.3  # BSR > 50000


def test_estimate_monthly_sales_us():
    """Test monthly sales estimation (daily * 30)."""
    assert estimate_monthly_sales(500) == 1500.0  # 50 * 30
    assert estimate_monthly_sales(50000) == 9.0   # 0.3 * 30


def test_unsupported_marketplace():
    """Test error for unsupported marketplaces."""
    with pytest.raises(ValueError, match="Unsupported marketplace"):
        estimate_daily_sales(1000, 'UK')


def test_negative_bsr():
    """Test handling of invalid negative BSR values."""
    with pytest.raises(ValueError):
        estimate_daily_sales(-100)
