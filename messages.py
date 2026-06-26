from datetime import datetime


def format_signal(result: dict) -> str:
    """VIP সিগন্যাল মেসেজ ফরম্যাট"""
    now = datetime.now().strftime("%d %b %Y | %H:%M")

    if result['confidence'] >= 80:
        conf_bar = "🟢🟢🟢🟢🟢"
    elif result['confidence'] >= 70:
        conf_bar = "🟢🟢🟢🟢⚪"
    elif result['confidence'] >= 60:
        conf_bar = "🟡🟡🟡⚪⚪"
    else:
        conf_bar = "🔴🔴⚪⚪⚪"

    trend_icon = {"UPTREND": "📈", "DOWNTREND": "📉", "SIDEWAYS": "➡️"}

    bos_line = f"\n⚠️ <b>BOS:</b> {result['bos']}" if result.get('bos') else ""

    reasons_text = "\n".join([f"  • {r}" for r in result.get('reasons', [])[:7]])

    signal_icon = "🟢 UP" if "UP" in result['signal'] and "NO" not in result['signal'] else \
                  "🔴 DOWN" if "DOWN" in result['signal'] else "⛔ NO TRADE"

    msg = f"""╔══════════════════════╗
🔐 <b>VIP SIGNAL</b>
╚══════════════════════╝

🕐 {now}
💱 <b>পেয়ার:</b> {result['asset']}
⏱️ <b>টাইমফ্রেম:</b> {result['timeframe']}
💲 <b>Price:</b> {result['price']:.5f}

━━━━━━━━━━━━━━━━━━━━
📊 <b>সিগন্যাল: {signal_icon}</b>
💪 <b>শক্তি:</b> {result['stars']}
{conf_bar} <b>{result['confidence']}%</b>
⏳ <b>Expiry:</b> {result['expiry']}
━━━━━━━━━━━━━━━━━━━━

🔍 <b>বিশ্লেষণ:</b>
  HTF ট্রেন্ড: {trend_icon.get(result['htf_trend'],'➡️')} {result['htf_trend']}
  LTF ট্রেন্ড: {trend_icon.get(result['ltf_trend'],'➡️')} {result['ltf_trend']}
  RSI: {result['rsi']} | ATR: {result['atr']}{bos_line}

📋 <b>কারণসমূহ:</b>
{reasons_text}

⚖️ UP={result['up_score']} | DOWN={result['down_score']}"""

    return msg


def format_no_signal(asset: str) -> str:
    return f"""⛔ <b>NO TRADE — {asset}</b>

এই মুহূর্তে সিগন্যাল দুর্বল।
কনফার্মেশন কম, ট্রেড না করাই ভালো।

🔄 একটু পরে আবার চেষ্টা করো।"""


def format_not_vip(admin_username: str, public_channel: str) -> str:
    return f"""🔒 <b>VIP সদস্যপদ প্রয়োজন</b>

এই সার্ভিসটি শুধুমাত্র VIP সদস্যদের জন্য।

━━━━━━━━━━━━━━━━━━━━
✅ <b>VIP হতে চাইলে:</b>
👤 Admin: {admin_username}

📢 <b>আমাদের রিভিউ ও ফলাফল দেখো:</b>
📣 Channel: {public_channel}
━━━━━━━━━━━━━━━━━━━━

VIP সদস্যরা পাবেন:
  • সব Forex পেয়ারের সিগন্যাল
  • টাইমফ্রেম সিলেকশন
  • অটো সিগন্যাল নোটিফিকেশন
  • HTF → LTF বিশ্লেষণ"""


def format_welcome_vip(name: str) -> str:
    return f"""🎉 <b>স্বাগতম, {name}!</b>

তুমি এখন VIP সদস্য। 🌟

নিচের বাটন দিয়ে সিগন্যাল নাও,
পেয়ার ও টাইমফ্রেম সেট করো।"""


def format_auto_signal_broadcast(result: dict) -> str:
    """অটো ব্রডকাস্টের জন্য ছোট ফরম্যাট"""
    now = datetime.now().strftime("%H:%M")
    icon = "🟢" if "UP" in result['signal'] and "NO" not in result['signal'] else "🔴"

    return f"""{icon} <b>{result['asset']}</b> | {result['timeframe']} | {now}

📊 <b>{result['signal']}</b>
💪 {result['stars']} | {result['confidence']}%
⏳ Expiry: {result['expiry']}
💲 Price: {result['price']:.5f}

<i>HTF: {result['htf_trend']} | RSI: {result['rsi']}</i>"""
