# Sales estimation service for the Amazon Sales Estimator.
# Calculates daily and monthly sales estimates based on scraped data.

def estimate_daily_sales(bsr: int, marketplace='US') -> float:
    """Estimate daily sales based on Best Sellers Rank (BSR).
    
    Args:
        bsr: The product's Best Sellers Rank.
        marketplace: Country code (default: 'US').
    
    Returns:
        Estimated daily sales as a float.
    """
    # Validate BSR input
    if bsr is None or bsr < 0:
        raise ValueError(f"Invalid BSR: {bsr}")
    
    # Configured thresholds for US marketplace
    if marketplace == 'US':
        if bsr < 1000:
            return 50.0
        elif bsr < 5000:
            return 20.0
        elif bsr < 20000:
            return 5.0
        elif bsr < 50000:
            return 1.0
        else:
            return 0.3
    else:
        raise ValueError(f"Unsupported marketplace: {marketplace}")


def estimate_monthly_sales(bsr: int, marketplace='US') -> float:
    """Estimate monthly sales by scaling daily sales by 30."""
    return estimate_daily_sales(bsr, marketplace) * 30
