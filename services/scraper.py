import re
import time
import random
import json
from threading import Lock
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from config import PROXY_URL, REQ_MIN_INTERVAL
import requests
import logging

# Global request throttling
_last_request_time = datetime.min
_request_lock = Lock()
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
]

logger = logging.getLogger(__name__)

def throttled_get(url, headers=None, proxy=None, min_interval=REQ_MIN_INTERVAL):
    """Thread-safe throttled GET request with UA rotation."""
    global _last_request_time
    
    with _request_lock:
        # Enforce minimum interval
        elapsed = (datetime.now() - _last_request_time).total_seconds()
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        
        _last_request_time = datetime.now()
    
    # Configure request
    headers = headers or {}
    headers.update({
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1"
    })
    
    proxies = {"http": proxy, "https": proxy} if proxy else None
    
    try:
        logger.debug("HTTP GET %s", url)
        response = requests.get(url, headers=headers, proxies=proxies, timeout=10)
        response.raise_for_status()
        return response.text
    except Exception as e:
        logger.warning("Request failed: %s", str(e))
        raise
def _is_bot_block(html: str) -> bool:
    if not html:
        return False
    signals = [
        "Robot Check",
        "not a robot",
        "Enter the characters you see",
        "automated access",
        "To discuss automated access"
    ]
    low = html.lower()
    return any(s.lower() in low for s in signals)

def _parse_ld_json(soup: BeautifulSoup) -> dict:
    try:
        for tag in soup.select('script[type="application/ld+json"]'):
            txt = tag.string or tag.get_text()
            if not txt:
                continue
            data = json.loads(txt)
            # Can be list or dict
            candidates = data if isinstance(data, list) else [data]
            for obj in candidates:
                if not isinstance(obj, dict):
                    continue
                name = obj.get('name')
                offers = obj.get('offers') or {}
                if isinstance(offers, list) and offers:
                    offers = offers[0]
                price = offers.get('price') if isinstance(offers, dict) else None
                agg = obj.get('aggregateRating') or {}
                reviews = agg.get('ratingCount')
                out = {}
                if name:
                    out['title'] = str(name).strip()
                if price is not None:
                    try:
                        out['price'] = float(str(price).replace(',', ''))
                    except Exception:
                        pass
                if reviews is not None:
                    try:
                        out['reviews'] = int(str(reviews).replace(',', ''))
                    except Exception:
                        pass
                if out:
                    return out
    except Exception:
        pass
    return {}

def _text(elem):
    return elem.get_text(strip=True) if elem else ''

def _parse_int(text: str):
    if not text:
        return None
    digits = re.findall(r"\d+[\d,]*", text)
    if not digits:
        return None
    try:
        return int(digits[0].replace(',', ''))
    except Exception:
        return None

def _parse_price_from_nodes(soup: BeautifulSoup):
    # Try common price locations (order matters: primary display first)
    selectors = [
        '#corePrice_feature_div .a-offscreen',
        '.reinventPricePriceToPayMargin .a-offscreen',
        '.apexPriceToPay span.a-offscreen',
        '.a-price .a-offscreen',
        '#priceblock_ourprice',
        '#priceblock_dealprice',
        '#price_inside_buybox',
    ]
    for css in selectors:
        node = soup.select_one(css)
        if node:
            txt = _text(node)
            m = re.search(r"([\$£€])?\s*([0-9][0-9,]*([\.][0-9]{1,2})?)", txt)
            if m:
                try:
                    return float(m.group(2).replace(',', ''))
                except Exception:
                    continue

    # Fallback: whole + fraction pieces
    whole = soup.select_one('span.a-price-whole')
    frac = soup.select_one('span.a-price-fraction')
    if whole:
        num = f"{_text(whole).replace(',', '')}.{_text(frac) if frac else '00'}"
        try:
            return float(num)
        except Exception:
            pass
    return None

def _parse_bsr(soup: BeautifulSoup):
    # Search for Best Sellers Rank text in various sections
    candidates = []
    try:
        candidates.extend(soup.select('#detailBulletsWrapper_feature_div li'))
        candidates.extend(soup.select('#detailBullets_feature_div li'))
        candidates.extend(soup.select('#productDetails_detailBullets_sections1 tr'))
        candidates.extend(soup.select('#prodDetails .content li'))
    except Exception:
        pass

    for node in candidates:
        txt = node.get_text(" ", strip=True)
        if re.search(r'(Amazon )?Best Sellers Rank', txt, re.I):
            m = re.search(r'#\s*([\d,]+)', txt)
            if m:
                try:
                    return int(m.group(1).replace(',', ''))
                except Exception:
                    continue

    # Direct string search fallback
    textnode = soup.find(string=re.compile(r'(Amazon )?Best Sellers Rank', re.I))
    if textnode:
        m = re.search(r'#\s*([\d,]+)', textnode)
        if m:
            try:
                return int(m.group(1).replace(',', ''))
            except Exception:
                return None
    return None

def parse_product(html):
    """Robust parser for Amazon product pages using multi-selector fallbacks.
    Always returns a dict payload; never returns None.
    """
    if _is_bot_block(html):
        logger.warning("Bot block detected in response HTML")
    soup = BeautifulSoup(html, 'html.parser')

    # Title fallbacks
    title = None
    for css in ['#productTitle', 'h1#title', 'span#productTitle']:
        node = soup.select_one(css)
        if node and _text(node):
            title = _text(node)
            break
    if not title:
        # meta og:title fallback
        meta = soup.select_one('meta[property="og:title"]')
        if meta and meta.get('content'):
            title = meta.get('content').strip()

    # Price (node selectors first)
    price = _parse_price_from_nodes(soup)

    # Reviews fallbacks
    reviews = None
    for css in ['#acrCustomerReviewText', '#acrPopover span.a-size-base', '#acrCustomerReviewText .a-size-base']:
        node = soup.select_one(css)
        if node:
            reviews = _parse_int(_text(node))
            if reviews is not None:
                break

    # BSR
    bsr = _parse_bsr(soup)

    # Buybox seller (simplified)
    buybox_seller = None
    for css in ['#merchant-info', '#tabular-buybox .tabular-buybox-text']:
        node = soup.select_one(css)
        if node and _text(node):
            buybox_seller = _text(node)
            break

    # Try ld+json as secondary source (fills missing fields only)
    ld = _parse_ld_json(soup)
    if not title and ld.get('title'):
        title = ld['title']
    if price is None and ld.get('price') is not None:
        price = ld['price']
    if reviews is None and ld.get('reviews') is not None:
        reviews = ld['reviews']

    payload = {
        'title': title,
        'price': price,
        'reviews': reviews,
        'bsr': bsr,
        'buybox_seller': buybox_seller
    }
    logger.debug("Parsed product payload: %s", payload)
    return payload

def _build_product_url(asin: str, domain: str) -> str:
    # Force English locale to stabilize selectors
    sep = '&' if '?' in domain else '?'
    return f"{domain}/dp/{asin}?language=en_US"

def fetch_product(asin, domain, max_retries=3):
    """High-level product fetcher with exponential backoff.
    Never returns None; on failure returns a payload with parsed fields possibly None.
    """
    url = _build_product_url(asin, domain)
    last_error = None
    
    for attempt in range(max_retries):
        try:
            html = throttled_get(url, proxy=PROXY_URL)
            data = parse_product(html)
            # Basic sanity: if all key fields are empty, log warn
            if not any([data.get('title'), data.get('price'), data.get('reviews'), data.get('bsr')]):
                logger.warning("Parsed empty payload for ASIN=%s", asin)
            return data
        except Exception as e:
            last_error = e
            if attempt == max_retries - 1:
                logger.error("Fetch failed after %s attempts for %s: %s", max_retries, asin, str(e))
                break
            wait_time = 2 ** attempt  # Exponential backoff
            logger.info("Retrying %s in %ss (attempt %s)", asin, wait_time, attempt + 1)
            time.sleep(wait_time)

    # Return structured payload even on total failure
    return {
        'title': None,
        'price': None,
        'reviews': None,
        'bsr': None,
        'buybox_seller': None,
        'error': str(last_error) if last_error else 'unknown'
    }
