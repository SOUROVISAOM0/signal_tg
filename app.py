import os
import logging
import asyncio
import threading
from flask import Flask, request, jsonify
from apscheduler.schedulers.background import BackgroundScheduler
from telegram import Update

from handlers import build_application, do_auto_scan
from database import get_config

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
RENDER_URL     = os.environ.get("RENDER_URL", "")

app = Flask(__name__)
tg_app = None


# ─────────────────────────────────────────
# Flask Routes
# ─────────────────────────────────────────

@app.route("/")
def index():
    return jsonify({
        "status": "✅ Forex VIP Signal Bot চালু আছে",
        "version": "2.0",
        "features": ["VIP System", "Multi Pair", "Timeframe Select", "Admin Panel"]
    })


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route(f"/webhook", methods=["POST"])
def webhook():
    if request.method == "POST":
        data = request.get_json()
        asyncio.run(process_update(data))
    return "ok"


@app.route("/scan")
def manual_scan():
    """ম্যানুয়াল স্ক্যান"""
    def run():
        asyncio.run(do_auto_scan(tg_app.bot))
    threading.Thread(target=run).start()
    return jsonify({"status": "স্ক্যান শুরু হয়েছে"})


async def process_update(data: dict):
    global tg_app
    if tg_app is None:
        return
    update = Update.de_json(data, tg_app.bot)
    async with tg_app:
        await tg_app.process_update(update)


# ─────────────────────────────────────────
# স্কেজুলার
# ─────────────────────────────────────────

def scheduled_scan():
    global tg_app
    if tg_app:
        asyncio.run(do_auto_scan(tg_app.bot))


def start_scheduler():
    interval = int(get_config("scan_interval") or "5")
    scheduler = BackgroundScheduler()
    scheduler.add_job(scheduled_scan, 'interval', minutes=interval, id='auto_scan')
    scheduler.start()
    logger.info(f"✅ Scheduler চালু — প্রতি {interval} মিনিটে স্ক্যান")
    return scheduler


# ─────────────────────────────────────────
# Main
# ─────────────────────────────────────────

def setup():
    global tg_app

    if not TELEGRAM_TOKEN:
        logger.error("❌ TELEGRAM_TOKEN নেই!")
        return

    tg_app = build_application(TELEGRAM_TOKEN)

    # Webhook সেট করো
    if RENDER_URL:
        async def set_wh():
            async with tg_app:
                await tg_app.bot.set_webhook(f"{RENDER_URL}/webhook")
                logger.info(f"✅ Webhook: {RENDER_URL}/webhook")
        asyncio.run(set_wh())

    # স্কেজুলার চালু করো
    start_scheduler()
    logger.info("✅ VIP Signal Bot সম্পূর্ণ প্রস্তুত!")


setup()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
