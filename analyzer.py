import pandas as pd
import pandas_ta as ta
import numpy as np


# ─────────────────────────────────────────
# ১. ইন্ডিকেটর ক্যালকুলেশন
# ─────────────────────────────────────────

def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """RSI, MACD, Bollinger Bands, EMA, Volume MA ক্যালকুলেট করো"""
    df = df.copy()

    # RSI
    df['rsi'] = ta.rsi(df['close'], length=14)

    # MACD
    macd = ta.macd(df['close'], fast=12, slow=26, signal=9)
    df['macd'] = macd['MACD_12_26_9']
    df['macd_signal'] = macd['MACDs_12_26_9']
    df['macd_hist'] = macd['MACDh_12_26_9']

    # Bollinger Bands
    bb = ta.bbands(df['close'], length=20, std=2)
    df['bb_upper'] = bb['BBU_20_2.0']
    df['bb_mid']   = bb['BBM_20_2.0']
    df['bb_lower'] = bb['BBL_20_2.0']

    # EMA
    df['ema9']  = ta.ema(df['close'], length=9)
    df['ema21'] = ta.ema(df['close'], length=21)
    df['ema50'] = ta.ema(df['close'], length=50)

    # Volume MA
    df['vol_ma'] = df['volume'].rolling(20).mean()

    # ATR (ভোলাটিলিটি)
    df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)

    return df


# ─────────────────────────────────────────
# ২. ট্রেন্ড বিশ্লেষণ
# ─────────────────────────────────────────

def analyze_trend(df: pd.DataFrame) -> dict:
    """HH/HL বা LH/LL দিয়ে ট্রেন্ড নির্ধারণ"""
    last = df.tail(30)

    highs = last['high'].values
    lows  = last['low'].values

    # Higher High / Higher Low চেক
    hh = highs[-1] > highs[-2] > highs[-3]
    hl = lows[-1]  > lows[-2]  > lows[-3]

    # Lower High / Lower Low চেক
    lh = highs[-1] < highs[-2] < highs[-3]
    ll = lows[-1]  < lows[-2]  < lows[-3]

    # EMA ট্রেন্ড
    row = df.iloc[-1]
    ema_bull = row['ema9'] > row['ema21'] > row['ema50']
    ema_bear = row['ema9'] < row['ema21'] < row['ema50']

    if (hh and hl) or ema_bull:
        trend = "UPTREND"
        strength = "★★★★★" if (hh and hl and ema_bull) else "★★★☆☆"
    elif (lh and ll) or ema_bear:
        trend = "DOWNTREND"
        strength = "★★★★★" if (lh and ll and ema_bear) else "★★★☆☆"
    else:
        trend = "SIDEWAYS"
        strength = "★★☆☆☆"

    # BOS (Break of Structure) চেক
    bos = None
    if df.iloc[-1]['close'] < df.tail(10)['low'].min():
        bos = "BEARISH BOS ⚠️"
    elif df.iloc[-1]['close'] > df.tail(10)['high'].max():
        bos = "BULLISH BOS ⚠️"

    return {"trend": trend, "strength": strength, "bos": bos}


# ─────────────────────────────────────────
# ৩. ক্যান্ডেলস্টিক প্যাটার্ন
# ─────────────────────────────────────────

def detect_candlestick_patterns(df: pd.DataFrame) -> list:
    """শেষ ৩টি ক্যান্ডেল দিয়ে প্যাটার্ন ডিটেক্ট করো"""
    patterns = []
    c = df.iloc[-1]   # বর্তমান ক্যান্ডেল
    p = df.iloc[-2]   # আগের ক্যান্ডেল
    pp = df.iloc[-3]  # তার আগের ক্যান্ডেল

    body_c  = abs(c['close']  - c['open'])
    body_p  = abs(p['close']  - p['open'])
    body_pp = abs(pp['close'] - pp['open'])

    upper_wick_c = c['high'] - max(c['close'], c['open'])
    lower_wick_c = min(c['close'], c['open']) - c['low']
    candle_range_c = c['high'] - c['low']

    bull_c  = c['close']  > c['open']
    bear_c  = c['close']  < c['open']
    bull_p  = p['close']  > p['open']
    bear_p  = p['close']  < p['open']
    bull_pp = pp['close'] > pp['open']
    bear_pp = pp['close'] < pp['open']

    # ── Hammer (Bullish)
    if (lower_wick_c >= 2 * body_c and
        upper_wick_c <= body_c * 0.3 and
        candle_range_c > 0):
        patterns.append(("Hammer 🔨", "UP", "★★★★"))

    # ── Shooting Star (Bearish)
    if (upper_wick_c >= 2 * body_c and
        lower_wick_c <= body_c * 0.3 and
        candle_range_c > 0):
        patterns.append(("Shooting Star 💫", "DOWN", "★★★★"))

    # ── Bullish Engulfing
    if (bear_p and bull_c and
        c['open'] < p['close'] and
        c['close'] > p['open']):
        patterns.append(("Bullish Engulfing 🟢", "UP", "★★★★★"))

    # ── Bearish Engulfing
    if (bull_p and bear_c and
        c['open'] > p['close'] and
        c['close'] < p['open']):
        patterns.append(("Bearish Engulfing 🔴", "DOWN", "★★★★★"))

    # ── Doji
    if candle_range_c > 0 and body_c / candle_range_c < 0.1:
        patterns.append(("Doji ⚪", "NEUTRAL", "★★★☆☆"))

    # ── Morning Star (Bullish)
    if (bear_pp and
        body_p < body_pp * 0.4 and
        bull_c and
        c['close'] > pp['open']):
        patterns.append(("Morning Star 🌅", "UP", "★★★★★"))

    # ── Evening Star (Bearish)
    if (bull_pp and
        body_p < body_pp * 0.4 and
        bear_c and
        c['close'] < pp['open']):
        patterns.append(("Evening Star 🌆", "DOWN", "★★★★★"))

    # ── Three White Soldiers
    if bull_c and bull_p and bull_pp and body_c > 0 and body_p > 0 and body_pp > 0:
        if c['close'] > p['close'] > pp['close']:
            patterns.append(("Three White Soldiers 🪖", "UP", "★★★★★"))

    # ── Three Black Crows
    if bear_c and bear_p and bear_pp:
        if c['close'] < p['close'] < pp['close']:
            patterns.append(("Three Black Crows 🐦‍⬛", "DOWN", "★★★★★"))

    # ── Bullish Marubozu
    if bull_c and upper_wick_c < body_c * 0.05 and lower_wick_c < body_c * 0.05:
        patterns.append(("Bullish Marubozu 📗", "UP", "★★★★"))

    # ── Bearish Marubozu
    if bear_c and upper_wick_c < body_c * 0.05 and lower_wick_c < body_c * 0.05:
        patterns.append(("Bearish Marubozu 📕", "DOWN", "★★★★"))

    # ── Tweezer Bottom
    if bear_p and bull_c and abs(p['low'] - c['low']) < candle_range_c * 0.02:
        patterns.append(("Tweezer Bottom 🔽", "UP", "★★★☆☆"))

    # ── Tweezer Top
    if bull_p and bear_c and abs(p['high'] - c['high']) < candle_range_c * 0.02:
        patterns.append(("Tweezer Top 🔼", "DOWN", "★★★☆☆"))

    return patterns


# ─────────────────────────────────────────
# ৪. চার্ট প্যাটার্ন
# ─────────────────────────────────────────

def detect_chart_patterns(df: pd.DataFrame) -> list:
    """Double Top/Bottom, Triangle, Flag ডিটেক্ট করো"""
    patterns = []
    window = df.tail(50)

    highs = window['high'].values
    lows  = window['low'].values

    # ── Double Top
    recent_highs = pd.Series(highs).nlargest(5).index.tolist()
    if len(recent_highs) >= 2:
        h1, h2 = highs[recent_highs[0]], highs[recent_highs[1]]
        if abs(h1 - h2) / max(h1, h2) < 0.002:
            patterns.append(("Double Top 🔺🔺", "DOWN", "★★★★"))

    # ── Double Bottom
    recent_lows = pd.Series(lows).nsmallest(5).index.tolist()
    if len(recent_lows) >= 2:
        l1, l2 = lows[recent_lows[0]], lows[recent_lows[1]]
        if abs(l1 - l2) / max(l1, l2) < 0.002:
            patterns.append(("Double Bottom 🔻🔻", "UP", "★★★★"))

    # ── Ascending Triangle (উপরে ফ্ল্যাট, নিচে উঠতি)
    high_std = np.std(highs[-15:])
    low_slope = np.polyfit(range(15), lows[-15:], 1)[0]
    if high_std < 0.0005 and low_slope > 0:
        patterns.append(("Ascending Triangle 📐", "UP", "★★★★"))

    # ── Descending Triangle (নিচে ফ্ল্যাট, উপরে নামতি)
    low_std = np.std(lows[-15:])
    high_slope = np.polyfit(range(15), highs[-15:], 1)[0]
    if low_std < 0.0005 and high_slope < 0:
        patterns.append(("Descending Triangle 📐", "DOWN", "★★★★"))

    # ── Bull Flag
    price_slope_20 = np.polyfit(range(20), window['close'].values[-20:], 1)[0]
    price_slope_5  = np.polyfit(range(5),  window['close'].values[-5:],  1)[0]
    if price_slope_20 > 0 and price_slope_5 < 0:
        patterns.append(("Bull Flag 🚩", "UP", "★★★★"))

    # ── Bear Flag
    if price_slope_20 < 0 and price_slope_5 > 0:
        patterns.append(("Bear Flag 🚩", "DOWN", "★★★★"))

    return patterns


# ─────────────────────────────────────────
# ৫. ইন্ডিকেটর সিগন্যাল
# ─────────────────────────────────────────

def indicator_signals(df: pd.DataFrame) -> dict:
    """RSI, MACD, BB দিয়ে সিগন্যাল"""
    row = df.iloc[-1]
    prev = df.iloc[-2]
    signals = {}

    # RSI
    rsi = row['rsi']
    if rsi < 30:
        signals['rsi'] = ("Oversold (RSI: {:.1f})".format(rsi), "UP")
    elif rsi > 70:
        signals['rsi'] = ("Overbought (RSI: {:.1f})".format(rsi), "DOWN")
    elif 40 <= rsi <= 60:
        signals['rsi'] = ("Neutral (RSI: {:.1f})".format(rsi), "NEUTRAL")
    else:
        bias = "UP" if rsi < 50 else "DOWN"
        signals['rsi'] = ("RSI: {:.1f}".format(rsi), bias)

    # MACD
    if row['macd'] > row['macd_signal'] and prev['macd'] <= prev['macd_signal']:
        signals['macd'] = ("MACD Bullish Crossover ✅", "UP")
    elif row['macd'] < row['macd_signal'] and prev['macd'] >= prev['macd_signal']:
        signals['macd'] = ("MACD Bearish Crossover ❌", "DOWN")
    elif row['macd'] > row['macd_signal']:
        signals['macd'] = ("MACD Bullish Zone", "UP")
    else:
        signals['macd'] = ("MACD Bearish Zone", "DOWN")

    # Bollinger Bands
    price = row['close']
    if price <= row['bb_lower']:
        signals['bb'] = ("Price at BB Lower (Oversold)", "UP")
    elif price >= row['bb_upper']:
        signals['bb'] = ("Price at BB Upper (Overbought)", "DOWN")
    elif price > row['bb_mid']:
        signals['bb'] = ("Price above BB Mid", "UP")
    else:
        signals['bb'] = ("Price below BB Mid", "DOWN")

    # Volume
    vol_ratio = row['volume'] / row['vol_ma'] if row['vol_ma'] > 0 else 1
    if vol_ratio > 1.5:
        signals['volume'] = ("High Volume ({:.1f}x avg) 📊".format(vol_ratio), "CONFIRM")
    elif vol_ratio < 0.7:
        signals['volume'] = ("Low Volume ({:.1f}x avg) 📉".format(vol_ratio), "WEAK")
    else:
        signals['volume'] = ("Normal Volume ({:.1f}x avg)".format(vol_ratio), "NEUTRAL")

    return signals


# ─────────────────────────────────────────
# ৬. HTF → LTF বায়াস
# ─────────────────────────────────────────

def htf_bias(htf_df: pd.DataFrame, ltf_df: pd.DataFrame) -> dict:
    """উচ্চ টাইমফ্রেম থেকে লো টাইমফ্রেমের বায়াস"""
    htf_trend = analyze_trend(htf_df)
    ltf_trend = analyze_trend(ltf_df)

    aligned = (
        htf_trend['trend'] == ltf_trend['trend'] and
        htf_trend['trend'] != "SIDEWAYS"
    )

    return {
        "htf_trend": htf_trend['trend'],
        "ltf_trend": ltf_trend['trend'],
        "aligned": aligned,
        "bias": htf_trend['trend']
    }


# ─────────────────────────────────────────
# ৭. ফাইনাল সিগন্যাল স্কোরিং
# ─────────────────────────────────────────

def generate_signal(
    ltf_df: pd.DataFrame,
    htf_df: pd.DataFrame,
    asset: str,
    ltf_name: str = "M5",
    htf_name: str = "H1"
) -> dict:
    """সব বিশ্লেষণ একত্রিত করে ফাইনাল সিগন্যাল দাও"""

    ltf_df = calculate_indicators(ltf_df)
    htf_df = calculate_indicators(htf_df)

    trend_info   = analyze_trend(ltf_df)
    candle_pats  = detect_candlestick_patterns(ltf_df)
    chart_pats   = detect_chart_patterns(ltf_df)
    ind_signals  = indicator_signals(ltf_df)
    bias_info    = htf_bias(htf_df, ltf_df)

    # স্কোরিং
    up_score   = 0
    down_score = 0
    reasons    = []

    # HTF ট্রেন্ড (সর্বোচ্চ ওজন)
    if bias_info['htf_trend'] == "UPTREND":
        up_score += 3
        reasons.append(f"HTF ({htf_name}) Uptrend ✅")
    elif bias_info['htf_trend'] == "DOWNTREND":
        down_score += 3
        reasons.append(f"HTF ({htf_name}) Downtrend ✅")

    # LTF ট্রেন্ড
    if trend_info['trend'] == "UPTREND":
        up_score += 2
        reasons.append(f"LTF ({ltf_name}) Uptrend")
    elif trend_info['trend'] == "DOWNTREND":
        down_score += 2
        reasons.append(f"LTF ({ltf_name}) Downtrend")

    # HTF-LTF Alignment বোনাস
    if bias_info['aligned']:
        if up_score > down_score:
            up_score += 2
        else:
            down_score += 2
        reasons.append("HTF-LTF Aligned ⚡")

    # ক্যান্ডেলস্টিক প্যাটার্ন
    for name, direction, strength in candle_pats:
        stars = strength.count('★')
        if direction == "UP":
            up_score += stars
            reasons.append(f"{name} → UP")
        elif direction == "DOWN":
            down_score += stars
            reasons.append(f"{name} → DOWN")

    # চার্ট প্যাটার্ন
    for name, direction, strength in chart_pats:
        stars = strength.count('★')
        if direction == "UP":
            up_score += stars
            reasons.append(f"{name} → UP")
        elif direction == "DOWN":
            down_score += stars
            reasons.append(f"{name} → DOWN")

    # ইন্ডিকেটর সিগন্যাল
    for key, (label, direction) in ind_signals.items():
        if direction == "UP":
            up_score += 1
            reasons.append(f"• {label}")
        elif direction == "DOWN":
            down_score += 1
            reasons.append(f"• {label}")
        elif direction == "CONFIRM":
            # ভলিউম কনফার্ম করে উইনিং সাইডকে
            if up_score > down_score:
                up_score += 1
            else:
                down_score += 1
            reasons.append(f"• {label}")
        else:
            reasons.append(f"• {label}")

    # ফাইনাল সিদ্ধান্ত
    total = up_score + down_score
    if total == 0:
        total = 1

    if up_score > down_score and up_score >= 8:
        signal    = "UP ✅"
        confidence = min(int((up_score / total) * 100), 95)
    elif down_score > up_score and down_score >= 8:
        signal    = "DOWN ✅"
        confidence = min(int((down_score / total) * 100), 95)
    else:
        signal    = "NO TRADE ❌"
        confidence = 0

    # স্টার রেটিং
    if confidence >= 80:
        star = "★★★★★"
    elif confidence >= 65:
        star = "★★★★☆"
    elif confidence >= 50:
        star = "★★★☆☆"
    else:
        star = "★★☆☆☆"

    # এক্সপায়ারি রেকমেন্ডেশন
    expiry_map = {"M1": "1 মিনিট", "M5": "5 মিনিট", "M15": "15 মিনিট", "H1": "1 ঘণ্টা"}
    expiry = expiry_map.get(ltf_name, "5 মিনিট")

    row = ltf_df.iloc[-1]

    return {
        "asset":      asset,
        "timeframe":  ltf_name,
        "signal":     signal,
        "confidence": confidence,
        "stars":      star,
        "up_score":   up_score,
        "down_score": down_score,
        "htf_trend":  bias_info['htf_trend'],
        "ltf_trend":  trend_info['trend'],
        "bos":        trend_info['bos'],
        "reasons":    reasons,
        "expiry":     expiry,
        "price":      row['close'],
        "rsi":        round(row['rsi'], 2) if not pd.isna(row['rsi']) else 0,
        "atr":        round(row['atr'], 5) if not pd.isna(row['atr']) else 0,
    }
