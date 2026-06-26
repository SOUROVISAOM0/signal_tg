from telegram import InlineKeyboardButton, InlineKeyboardMarkup

ALL_PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD",
    "USD/CAD", "EUR/GBP", "GBP/JPY", "EUR/JPY",
    "USD/CHF", "NZD/USD"
]

TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4"]
TF_LABELS = {
    "M1": "1 মিনিট", "M5": "5 মিনিট", "M15": "15 মিনিট",
    "M30": "30 মিনিট", "H1": "1 ঘণ্টা", "H4": "4 ঘণ্টা",
}


def main_menu_vip():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 সিগন্যাল নাও", callback_data="get_signal"),
            InlineKeyboardButton("⚙️ সেটিংস", callback_data="settings"),
        ],
        [
            InlineKeyboardButton("💱 পেয়ার বেছে নাও", callback_data="select_pairs"),
            InlineKeyboardButton("⏱️ টাইমফ্রেম", callback_data="select_tf"),
        ],
        [
            InlineKeyboardButton("🔔 অটো ON/OFF", callback_data="toggle_auto"),
            InlineKeyboardButton("📈 আমার স্ট্যাটাস", callback_data="my_status"),
        ],
    ])


def main_menu_free():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 সিগন্যাল নাও", callback_data="get_signal")],
        [
            InlineKeyboardButton("💱 পেয়ার বেছে নাও", callback_data="select_pairs"),
            InlineKeyboardButton("⏱️ টাইমফ্রেম", callback_data="select_tf"),
        ],
        [InlineKeyboardButton("🔑 API Key দাও/আপডেট", callback_data="submit_key")],
        [InlineKeyboardButton("💎 VIP Token দিয়ে Upgrade করো", callback_data="redeem_token")],
    ])


def pairs_keyboard(selected_pairs: list):
    buttons = []
    row = []
    for i, pair in enumerate(ALL_PAIRS):
        tick = "✅ " if pair in selected_pairs else ""
        row.append(InlineKeyboardButton(
            f"{tick}{pair}", callback_data=f"pair_toggle_{pair}"
        ))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([
        InlineKeyboardButton("✔️ সেভ করো", callback_data="pairs_save"),
        InlineKeyboardButton("🔙 ফিরে যাও", callback_data="back_main"),
    ])
    return InlineKeyboardMarkup(buttons)


def timeframe_keyboard(current_tf: str):
    buttons = []
    row = []
    for i, tf in enumerate(TIMEFRAMES):
        tick = "✅ " if tf == current_tf else ""
        row.append(InlineKeyboardButton(
            f"{tick}{TF_LABELS[tf]}", callback_data=f"tf_select_{tf}"
        ))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("🔙 ফিরে যাও", callback_data="back_main")])
    return InlineKeyboardMarkup(buttons)


def signal_action_keyboard(asset_raw: str, tf: str):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔄 রিফ্রেশ", callback_data=f"refresh_{asset_raw}_{tf}"),
            InlineKeyboardButton("📊 অন্য পেয়ার", callback_data="get_signal"),
        ],
        [InlineKeyboardButton("🔙 মেইন মেনু", callback_data="back_main")],
    ])


def pick_pair_keyboard(user_pairs: list, tf: str):
    buttons = []
    row = []
    for pair in user_pairs:
        raw = pair.replace("/", "")
        row.append(InlineKeyboardButton(pair, callback_data=f"signal_{raw}_{tf}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("🔙 ফিরে যাও", callback_data="back_main")])
    return InlineKeyboardMarkup(buttons)


def admin_panel_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎫 Token তৈরি করো", callback_data="admin_create_token"),
            InlineKeyboardButton("📋 Token লিস্ট", callback_data="admin_token_list"),
        ],
        [
            InlineKeyboardButton("👥 VIP লিস্ট", callback_data="admin_vip_list"),
            InlineKeyboardButton("❌ VIP সরাও", callback_data="admin_remove_vip"),
        ],
        [
            InlineKeyboardButton("🔑 API Pool স্ট্যাটাস", callback_data="admin_api_stats"),
            InlineKeyboardButton("📊 স্ট্যাটিস্টিক্স", callback_data="admin_stats"),
        ],
        [
            InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
            InlineKeyboardButton("⚙️ Config", callback_data="admin_config"),
        ],
        [InlineKeyboardButton("🔄 এখনই স্ক্যান করো", callback_data="admin_scan")],
    ])


def admin_config_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Public Channel", callback_data="cfg_channel")],
        [InlineKeyboardButton("👤 Admin Username", callback_data="cfg_admin_user")],
        [InlineKeyboardButton("📊 Min Confidence", callback_data="cfg_confidence")],
        [InlineKeyboardButton("⏱️ Scan Interval", callback_data="cfg_interval")],
        [InlineKeyboardButton("⏰ Free Key Hours", callback_data="cfg_key_hours")],
        [InlineKeyboardButton("🔙 Admin Panel", callback_data="back_admin")],
    ])


def token_days_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("7 দিন", callback_data="token_days_7"),
            InlineKeyboardButton("15 দিন", callback_data="token_days_15"),
            InlineKeyboardButton("30 দিন", callback_data="token_days_30"),
        ],
        [
            InlineKeyboardButton("60 দিন", callback_data="token_days_60"),
            InlineKeyboardButton("90 দিন", callback_data="token_days_90"),
            InlineKeyboardButton("365 দিন", callback_data="token_days_365"),
        ],
        [InlineKeyboardButton("🔙 বাতিল", callback_data="back_admin")],
    ])


def back_to_main():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 মেইন মেনু", callback_data="back_main")]
    ])


def back_to_admin():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 Admin Panel", callback_data="back_admin")]
    ])
