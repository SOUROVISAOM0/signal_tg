import requests
import pandas as pd
import os
from datetime import datetime

BASE_URL = "https://api.twelvedata.com"

SUPPORTED_PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD",
    "USD/CAD", "EUR/GBP", "GBP/JPY", "EUR/JPY",
    "USD/CHF", "NZD/USD"
]

TIMEFRAME_MAP = {
    "M1": "1min", "M5": "5min", "M15": "15min",
    "M30": "30min", "H1": "1h", "H4": "4h", "D1": "1day",
}


def fetch_candles(symbol: str, interval: str, outputsize: int = 100,
                  api_key: str = None) -> pd.DataFrame | None:
    """
    api_key: Free user-এর নিজের key অথবা pool থেকে আনা key
    """
    if not api_key:
        return None

    tf = TIMEFRAME_MAP.get(interval, "5min")
    params = {
        "symbol": symbol, "interval": tf,
        "outputsize": outputsize, "apikey": api_key, "format": "JSON",
    }

    try:
        resp = requests.get(f"{BASE_URL}/time_series", params=params, timeout=10)
        data = resp.json()

        if data.get("status") == "error":
            print(f"[API Error] {data.get('message')} | key: {api_key[:8]}...")
            return None

        values = data.get("values", [])
        if not values:
            return None

        df = pd.DataFrame(values)
        df = df.rename(columns={
            "datetime": "time", "open": "open", "high": "high",
            "low": "low", "close": "close", "volume": "volume",
        })
        df['open']  = df['open'].astype(float)
        df['high']  = df['high'].astype(float)
        df['low']   = df['low'].astype(float)
        df['close'] = df['close'].astype(float)

        if 'volume' not in df.columns or (df['volume'] == '0').all():
            df['volume'] = (df['high'] - df['low']) * 10000
        df['volume'] = df['volume'].astype(float)

        return df.sort_values('time').reset_index(drop=True)

    except Exception as e:
        print(f"[Fetch Error] {e}")
        return None


def validate_api_key(api_key: str) -> bool:
    """API key যাচাই করো"""
    try:
        resp = requests.get(f"{BASE_URL}/price",
                            params={"symbol": "EUR/USD", "apikey": api_key},
                            timeout=8)
        data = resp.json()
        return "price" in data
    except:
        return False


def fetch_pair_for_user(symbol: str, ltf: str, htf: str,
                        api_key: str) -> dict | None:
    """একজন user-এর key দিয়ে ডেটা আনো"""
    ltf_df = fetch_candles(symbol, ltf, outputsize=100, api_key=api_key)
    htf_df = fetch_candles(symbol, htf, outputsize=100, api_key=api_key)
    if ltf_df is None or htf_df is None:
        return None
    return {"ltf": ltf_df, "htf": htf_df}
