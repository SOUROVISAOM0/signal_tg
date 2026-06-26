import os
import logging
from telegram import Update, Bot
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)

from database import (
    init_db, is_vip, add_vip, remove_vip, get_all_vip,
    get_user_settings, save_user_settings, get_config, set_config,
    log_signal, get_signal_stats, get_all_active_vip_ids, get_vip_info
)
from keyboards import (
    main_menu_keyboard, pairs_keyboard, timeframe_keyboard,
    signal_action_keyboard, pick_pair_keyboard, admin_panel_keyboard,
    admin_config_keyboard, back_to_main, back_to_admin, ALL_PAIRS
)
from messages import (
    format_signal, format_no_signal, format_not_vip,
    format_welcome_vip, format_auto_signal_broadcast
)
from data_fetcher import fetch_pair_data
from analyzer import generate_signal

logger = logging.getLogger(__name__)

ADMIN_IDS_STR = os.environ.get("ADMIN_IDS", "")
ADMIN_IDS = [int(x.strip()) for x in ADMIN_IDS_STR.split(",") if x.strip().isdigit()]

# ConversationHandler states
WAIT_ADD_ID, WAIT_REMOVE_ID, WAIT_BROADCAST, WAIT_CONFIG_VAL = range(4)
_pending_config_key = {}  # user_id → config key


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


# ─────────────────────────────────────────
# /start
# ─────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid = user.id

    if is_admin(uid):
        await update.message.reply_text(
            f"👑 <b>Admin Panel-এ স্বাগতম!</b>\n\n"
            f"নাম: {user.full_name}\nID: <code>{uid}</code>",
            parse_mode="HTML",
            reply_markup=admin_panel_keyboard()
        )
        return

    if is_vip(uid):
        settings = get_user_settings(uid)
        await update.message.reply_text(
            format_welcome_vip(user.first_name),
            parse_mode="HTML",
            reply_markup=main_menu_keyboard()
        )
    else:
        admin_user = get_config("admin_username")
        pub_ch = get_config("public_channel")
        await update.message.reply_text(
            format_not_vip(admin_user, pub_ch),
            parse_mode="HTML"
        )


# ─────────────────────────────────────────
# /admin — Admin Panel
# ─────────────────────────────────────────
async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    await update.message.reply_text(
        "👑 <b>Admin Panel</b>",
        parse_mode="HTML",
        reply_markup=admin_panel_keyboard()
    )


# ─────────────────────────────────────────
# Callback Query Handler (সব বাটন)
# ─────────────────────────────────────────
async def handle_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    data = query.data

    # ══ ADMIN CALLBACKS ══════════════════════
    if data == "back_admin":
        if not is_admin(uid): return
        await query.edit_message_text(
            "👑 <b>Admin Panel</b>", parse_mode="HTML",
            reply_markup=admin_panel_keyboard()
        )
        return

    if data == "admin_list":
        if not is_admin(uid): return
        vips = get_all_vip()
        if not vips:
            txt = "📭 কোনো VIP সদস্য নেই।"
        else:
            lines = []
            for v in vips:
                exp = v['expires_at'] or "মেয়াদ নেই"
                uname = f"@{v['username']}" if v['username'] else "—"
                lines.append(
                    f"• <b>{v['full_name']}</b> ({uname})\n"
                    f"  ID: <code>{v['user_id']}</code> | Expiry: {exp}"
                )
            txt = f"👥 <b>VIP সদস্য ({len(vips)} জন):</b>\n\n" + "\n\n".join(lines)
        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=back_to_admin())
        return

    if data == "admin_stats":
        if not is_admin(uid): return
        stats = get_signal_stats()
        vip_count = len(get_all_vip())
        await query.edit_message_text(
            f"📊 <b>বট স্ট্যাটিস্টিক্স</b>\n\n"
            f"👥 VIP সদস্য: <b>{vip_count}</b>\n"
            f"📈 মোট সিগন্যাল: <b>{stats['total']}</b>\n"
            f"📅 আজকের সিগন্যাল: <b>{stats['today']}</b>",
            parse_mode="HTML", reply_markup=back_to_admin()
        )
        return

    if data == "admin_scan":
        if not is_admin(uid): return
        await query.edit_message_text("⏳ স্ক্যান করছি...", parse_mode="HTML")
        await do_auto_scan(ctx.bot)
        await query.edit_message_text(
            "✅ স্ক্যান সম্পন্ন! শক্তিশালী সিগন্যাল পাঠানো হয়েছে।",
            parse_mode="HTML", reply_markup=back_to_admin()
        )
        return

    if data == "admin_config":
        if not is_admin(uid): return
        ch = get_config("public_channel")
        au = get_config("admin_username")
        mc = get_config("min_confidence")
        si = get_config("scan_interval")
        await query.edit_message_text(
            f"⚙️ <b>বর্তমান কনফিগ:</b>\n\n"
            f"📢 Channel: {ch}\n"
            f"👤 Admin: {au}\n"
            f"📊 Min Confidence: {mc}%\n"
            f"⏱️ Scan Interval: {si} মিনিট",
            parse_mode="HTML", reply_markup=admin_config_keyboard()
        )
        return

    # ══ VIP CALLBACKS ════════════════════════
    if not is_vip(uid) and not is_admin(uid):
        admin_user = get_config("admin_username")
        pub_ch = get_config("public_channel")
        await query.edit_message_text(
            format_not_vip(admin_user, pub_ch),
            parse_mode="HTML"
        )
        return

    if data == "back_main":
        await query.edit_message_text(
            "📊 মেইন মেনু:",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard()
        )
        return

    # ── Settings ─────────────────────────────
    if data == "settings":
        settings = get_user_settings(uid)
        pairs = settings['pairs']
        tf = settings['timeframe']
        auto = "✅ চালু" if settings['auto_signal'] else "❌ বন্ধ"
        await query.edit_message_text(
            f"⚙️ <b>তোমার সেটিংস:</b>\n\n"
            f"💱 পেয়ার: <b>{pairs}</b>\n"
            f"⏱️ টাইমফ্রেম: <b>{tf}</b>\n"
            f"🔔 অটো সিগন্যাল: <b>{auto}</b>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard()
        )
        return

    # ── পেয়ার সিলেকশন ───────────────────────
    if data == "select_pairs":
        settings = get_user_settings(uid)
        selected = settings['pairs'].split(",")
        await query.edit_message_text(
            "💱 <b>পেয়ার বেছে নাও</b>\n\n✅ = সিলেক্টেড | ক্লিক করলে টগল হবে",
            parse_mode="HTML",
            reply_markup=pairs_keyboard(selected)
        )
        return

    if data.startswith("pair_toggle_"):
        pair = data.replace("pair_toggle_", "")
        settings = get_user_settings(uid)
        selected = settings['pairs'].split(",") if settings['pairs'] else []
        if pair in selected:
            selected.remove(pair)
        else:
            selected.append(pair)
        if not selected:
            selected = ["EUR/USD"]
        save_user_settings(uid, pairs=",".join(selected))
        await query.edit_message_text(
            "💱 <b>পেয়ার বেছে নাও</b>\n\n✅ = সিলেক্টেড | ক্লিক করলে টগল হবে",
            parse_mode="HTML",
            reply_markup=pairs_keyboard(selected)
        )
        return

    if data == "pairs_save":
        settings = get_user_settings(uid)
        await query.edit_message_text(
            f"✅ পেয়ার সেভ হয়েছে!\n\n💱 <b>{settings['pairs']}</b>",
            parse_mode="HTML",
            reply_markup=back_to_main()
        )
        return

    # ── টাইমফ্রেম সিলেকশন ───────────────────
    if data == "select_tf":
        settings = get_user_settings(uid)
        await query.edit_message_text(
            "⏱️ <b>টাইমফ্রেম বেছে নাও:</b>",
            parse_mode="HTML",
            reply_markup=timeframe_keyboard(settings['timeframe'])
        )
        return

    if data.startswith("tf_select_"):
        tf = data.replace("tf_select_", "")
        save_user_settings(uid, timeframe=tf)
        settings = get_user_settings(uid)
        await query.edit_message_text(
            f"✅ টাইমফ্রেম সেট হয়েছে: <b>{tf}</b>",
            parse_mode="HTML",
            reply_markup=timeframe_keyboard(tf)
        )
        return

    # ── অটো সিগন্যাল টগল ────────────────────
    if data == "toggle_auto":
        settings = get_user_settings(uid)
        new_val = 0 if settings['auto_signal'] else 1
        save_user_settings(uid, auto_signal=new_val)
        status = "✅ চালু" if new_val else "❌ বন্ধ"
        await query.edit_message_text(
            f"🔔 অটো সিগন্যাল: <b>{status}</b>",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard()
        )
        return

    # ── My Status ────────────────────────────
    if data == "my_status":
        info = get_vip_info(uid)
        settings = get_user_settings(uid)
        if info:
            exp = info['expires_at'] or "সীমাহীন"
            added = info['added_at']
            await query.edit_message_text(
                f"📈 <b>তোমার VIP স্ট্যাটাস:</b>\n\n"
                f"👤 নাম: {info['full_name']}\n"
                f"🆔 ID: <code>{uid}</code>\n"
                f"📅 যোগ দিয়েছ: {added}\n"
                f"⏰ মেয়াদ: {exp}\n\n"
                f"💱 পেয়ার: {settings['pairs']}\n"
                f"⏱️ টাইমফ্রেম: {settings['timeframe']}\n"
                f"🔔 অটো: {'✅' if settings['auto_signal'] else '❌'}",
                parse_mode="HTML",
                reply_markup=back_to_main()
            )
        return

    # ── সিগন্যাল নাও ─────────────────────────
    if data == "get_signal":
        settings = get_user_settings(uid)
        pairs = [p.strip() for p in settings['pairs'].split(",") if p.strip()]
        tf = settings['timeframe']
        if len(pairs) == 1:
            # সরাসরি সিগন্যাল দাও
            await query.edit_message_text(f"⏳ {pairs[0]} বিশ্লেষণ করছি...", parse_mode="HTML")
            await send_signal_to_user(query, pairs[0], tf, uid)
        else:
            # পেয়ার বেছে নিতে বলো
            await query.edit_message_text(
                f"💱 <b>কোন পেয়ারের সিগন্যাল চাও?</b>\n⏱️ টাইমফ্রেম: {tf}",
                parse_mode="HTML",
                reply_markup=pick_pair_keyboard(pairs, tf)
            )
        return

    if data.startswith("signal_") or data.startswith("refresh_"):
        parts = data.split("_", 2)
        asset = parts[1] + "/" + parts[2].split("_")[0] if "/" not in parts[1] else "_".join(parts[1:])

        # সঠিকভাবে asset ও tf পার্স করো
        raw = data.replace("signal_", "").replace("refresh_", "")
        # format: EURUSD_M5 or EUR/USD_M5
        if "_" in raw:
            seg = raw.rsplit("_", 1)
            asset_raw, tf_raw = seg[0], seg[1]
            asset = asset_raw if "/" in asset_raw else asset_raw[:3] + "/" + asset_raw[3:]
            tf = tf_raw
        else:
            settings = get_user_settings(uid)
            tf = settings['timeframe']
            asset = raw if "/" in raw else raw[:3] + "/" + raw[3:]

        await query.edit_message_text(f"⏳ {asset} ({tf}) বিশ্লেষণ করছি...", parse_mode="HTML")
        await send_signal_to_user(query, asset, tf, uid)
        return


async def send_signal_to_user(query, asset: str, tf: str, uid: int):
    """সিগন্যাল তৈরি করে পাঠাও"""
    tf_map = {"M1": "M1", "M5": "M5", "M15": "M15", "M30": "M30", "H1": "H1", "H4": "H4"}
    htf_map = {"M1": "M5", "M5": "H1", "M15": "H1", "M30": "H4", "H1": "H4", "H4": "D1"}

    ltf = tf_map.get(tf, "M5")
    htf = htf_map.get(tf, "H1")

    try:
        from data_fetcher import fetch_candles
        ltf_df = fetch_candles(asset, ltf, outputsize=100)
        htf_df = fetch_candles(asset, htf, outputsize=100)

        if ltf_df is None or htf_df is None:
            await query.edit_message_text(
                "❌ ডেটা পাওয়া যায়নি। একটু পরে আবার চেষ্টা করো।",
                reply_markup=back_to_main()
            )
            return

        result = generate_signal(ltf_df, htf_df, asset, ltf, htf)
        log_signal(uid, asset, tf, result['signal'], result['confidence'])

        if "NO TRADE" in result['signal']:
            txt = format_no_signal(asset)
            kb = signal_action_keyboard(asset.replace("/", ""), tf)
        else:
            txt = format_signal(result)
            kb = signal_action_keyboard(asset.replace("/", ""), tf)

        await query.edit_message_text(txt, parse_mode="HTML", reply_markup=kb)

    except Exception as e:
        logger.error(f"Signal error: {e}")
        await query.edit_message_text(
            f"⚠️ সিগন্যাল তৈরিতে সমস্যা হয়েছে: {str(e)[:100]}",
            reply_markup=back_to_main()
        )


# ─────────────────────────────────────────
# Admin ConversationHandler
# ─────────────────────────────────────────
async def admin_add_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    await update.callback_query.answer()
    await update.callback_query.edit_message_text(
        "➕ <b>VIP যোগ করো</b>\n\n"
        "ইউজারের Telegram ID পাঠাও:\n"
        "<i>Format: 123456789 নাম [মেয়াদ যেমন 2024-12-31]</i>\n\n"
        "শুধু ID পাঠালেও হবে।\n/cancel — বাতিল করো",
        parse_mode="HTML"
    )
    return WAIT_ADD_ID


async def admin_add_receive(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    text = update.message.text.strip()
    if text == "/cancel":
        await update.message.reply_text("❌ বাতিল।", reply_markup=admin_panel_keyboard())
        return ConversationHandler.END

    parts = text.split()
    try:
        user_id = int(parts[0])
        name = parts[1] if len(parts) > 1 else "VIP User"
        expires = parts[2] if len(parts) > 2 else None
        username = ""

        ok = add_vip(user_id, username, name, update.effective_user.id, expires)
        if ok:
            # VIP-কে নোটিফাই করো
            try:
                await ctx.bot.send_message(
                    chat_id=user_id,
                    text=format_welcome_vip(name),
                    parse_mode="HTML",
                    reply_markup=main_menu_keyboard()
                )
            except:
                pass
            exp_txt = f"মেয়াদ: {expires}" if expires else "মেয়াদ নেই"
            await update.message.reply_text(
                f"✅ <b>VIP যোগ হয়েছে!</b>\n\n"
                f"👤 নাম: {name}\n🆔 ID: <code>{user_id}</code>\n📅 {exp_txt}",
                parse_mode="HTML",
                reply_markup=admin_panel_keyboard()
            )
        else:
            await update.message.reply_text("❌ যোগ করা যায়নি।", reply_markup=admin_panel_keyboard())
    except Exception as e:
        await update.message.reply_text(f"⚠️ ফরম্যাট ঠিক নেই: {e}", reply_markup=admin_panel_keyboard())

    return ConversationHandler.END


async def admin_remove_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    await update.callback_query.answer()
    vips = get_all_vip()
    if not vips:
        await update.callback_query.edit_message_text("📭 কোনো VIP সদস্য নেই।", reply_markup=back_to_admin())
        return ConversationHandler.END
    lines = [f"• <code>{v['user_id']}</code> — {v['full_name']}" for v in vips]
    await update.callback_query.edit_message_text(
        "❌ <b>VIP সরাও</b>\n\nকোন ID সরাবে?\n\n" + "\n".join(lines) + "\n\n/cancel — বাতিল",
        parse_mode="HTML"
    )
    return WAIT_REMOVE_ID


async def admin_remove_receive(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    text = update.message.text.strip()
    if text == "/cancel":
        await update.message.reply_text("❌ বাতিল।", reply_markup=admin_panel_keyboard())
        return ConversationHandler.END
    try:
        user_id = int(text)
        ok = remove_vip(user_id)
        if ok:
            try:
                await ctx.bot.send_message(
                    chat_id=user_id,
                    text="⚠️ তোমার VIP সদস্যপদ বাতিল করা হয়েছে।\nবিস্তারিতের জন্য Admin-এর সাথে যোগাযোগ করো।"
                )
            except:
                pass
            await update.message.reply_text(
                f"✅ <code>{user_id}</code> VIP থেকে সরানো হয়েছে।",
                parse_mode="HTML", reply_markup=admin_panel_keyboard()
            )
        else:
            await update.message.reply_text("❌ সরানো যায়নি।", reply_markup=admin_panel_keyboard())
    except:
        await update.message.reply_text("⚠️ শুধু Telegram ID দাও।", reply_markup=admin_panel_keyboard())
    return ConversationHandler.END


async def admin_broadcast_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    await update.callback_query.answer()
    vip_count = len(get_all_vip())
    await update.callback_query.edit_message_text(
        f"📢 <b>Broadcast</b>\n\n{vip_count} জন VIP সদস্যকে মেসেজ পাঠাবে।\n\nমেসেজ লিখো:\n/cancel — বাতিল",
        parse_mode="HTML"
    )
    return WAIT_BROADCAST


async def admin_broadcast_receive(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    text = update.message.text.strip()
    if text == "/cancel":
        await update.message.reply_text("❌ বাতিল।", reply_markup=admin_panel_keyboard())
        return ConversationHandler.END

    vip_ids = get_all_active_vip_ids()
    sent, failed = 0, 0
    for vid in vip_ids:
        try:
            await ctx.bot.send_message(
                chat_id=vid,
                text=f"📢 <b>Admin Message:</b>\n\n{text}",
                parse_mode="HTML"
            )
            sent += 1
        except:
            failed += 1

    await update.message.reply_text(
        f"✅ Broadcast সম্পন্ন!\n✉️ পাঠানো: {sent}\n❌ ব্যর্থ: {failed}",
        reply_markup=admin_panel_keyboard()
    )
    return ConversationHandler.END


async def admin_config_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    await update.callback_query.answer()
    data = update.callback_query.data
    key_map = {
        "cfg_channel": "public_channel",
        "cfg_admin_user": "admin_username",
        "cfg_confidence": "min_confidence",
        "cfg_interval": "scan_interval",
    }
    cfg_key = key_map.get(data)
    if not cfg_key: return ConversationHandler.END

    _pending_config_key[update.effective_user.id] = cfg_key
    current = get_config(cfg_key)
    await update.callback_query.edit_message_text(
        f"⚙️ <b>{cfg_key}</b> সেট করো\n\nবর্তমান: <code>{current}</code>\n\nনতুন মান দাও:\n/cancel — বাতিল",
        parse_mode="HTML"
    )
    return WAIT_CONFIG_VAL


async def admin_config_receive(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return ConversationHandler.END
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "/cancel":
        await update.message.reply_text("❌ বাতিল।", reply_markup=admin_panel_keyboard())
        return ConversationHandler.END

    cfg_key = _pending_config_key.get(uid)
    if cfg_key:
        set_config(cfg_key, text)
        await update.message.reply_text(
            f"✅ <b>{cfg_key}</b> = <code>{text}</code> সেট হয়েছে!",
            parse_mode="HTML", reply_markup=admin_panel_keyboard()
        )
    return ConversationHandler.END


# ─────────────────────────────────────────
# অটো ব্রডকাস্ট ফাংশন
# ─────────────────────────────────────────
async def do_auto_scan(bot: Bot):
    """সব VIP-কে তাদের পছন্দের পেয়ার অনুযায়ী সিগন্যাল পাঠাও"""
    from data_fetcher import fetch_candles
    min_conf = int(get_config("min_confidence") or "70")
    vip_ids = get_all_active_vip_ids()

    for uid in vip_ids:
        settings = get_user_settings(uid)
        if not settings['auto_signal']:
            continue

        tf = settings['timeframe']
        htf_map = {"M1": "M5", "M5": "H1", "M15": "H1", "M30": "H4", "H1": "H4", "H4": "D1"}
        htf = htf_map.get(tf, "H1")

        pairs = [p.strip() for p in settings['pairs'].split(",") if p.strip()]
        for asset in pairs:
            try:
                ltf_df = fetch_candles(asset, tf, outputsize=100)
                htf_df = fetch_candles(asset, htf, outputsize=100)
                if ltf_df is None or htf_df is None:
                    continue

                result = generate_signal(ltf_df, htf_df, asset, tf, htf)

                if result['confidence'] >= min_conf and "NO TRADE" not in result['signal']:
                    msg = format_auto_signal_broadcast(result)
                    await bot.send_message(
                        chat_id=uid,
                        text=msg,
                        parse_mode="HTML",
                        reply_markup=signal_action_keyboard(asset.replace("/", ""), tf)
                    )
                    log_signal(uid, asset, tf, result['signal'], result['confidence'])

            except Exception as e:
                logger.error(f"Auto scan [{uid}][{asset}]: {e}")


# ─────────────────────────────────────────
# Application বিল্ড
# ─────────────────────────────────────────
def build_application(token: str) -> Application:
    init_db()
    app = Application.builder().token(token).build()

    # সাধারণ কমান্ড
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", cmd_admin))

    # Admin Conversation — VIP Add
    app.add_handler(ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_add_start, pattern="^admin_add$")],
        states={WAIT_ADD_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_add_receive)]},
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    ))

    # Admin Conversation — VIP Remove
    app.add_handler(ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_remove_start, pattern="^admin_remove$")],
        states={WAIT_REMOVE_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_remove_receive)]},
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    ))

    # Admin Conversation — Broadcast
    app.add_handler(ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_broadcast_start, pattern="^admin_broadcast$")],
        states={WAIT_BROADCAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_broadcast_receive)]},
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    ))

    # Admin Conversation — Config
    app.add_handler(ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_config_start, pattern="^cfg_")],
        states={WAIT_CONFIG_VAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, admin_config_receive)]},
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    ))

    # সব Callback
    app.add_handler(CallbackQueryHandler(handle_callback))

    return app
