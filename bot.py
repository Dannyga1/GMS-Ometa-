# GMS (Ometa) - Auto Trade Bot
# Chart: 1m,5m,15m,30m,1h,1d | Pairs: All Forex | Mode: Demo / Real
# Telegram message: Only ENTRY / SL / TP1 / TP2 - No sweep word

import asyncio
import json
import websockets
import requests

# ============ SETTINGS - PUT YOUR OWN HERE, NO SEND AM FOR CHAT ============
DERIV_TOKEN_DEMO = "PUT_YOUR_DEMO_TOKEN_HERE"
DERIV_TOKEN_REAL = "PUT_YOUR_REAL_TOKEN_HERE"
TELEGRAM_BOT_TOKEN = ""9145187122:AAG5svU1P8gl1SyONIb457V4R-9v1CKZcKQ""
TELEGRAM_CHAT_ID = "7560264445"

MODE = "Demo"  # Change to "Real" when ready
AMOUNT = 1
DURATION = 5  # 5 Minutes
DURATION_UNIT = "m"

# All Forex Pairs
PAIRS = ["XAUUSD","EURUSD","GBPUSD","USDJPY","AUDUSD","USDCAD","NZDUSD",
         "EURGBP","EURJPY","GBPJPY","USDCHF","XAGUSD","US30","NAS100","GBPCHF"]

# Wallet Limits
DEPOSIT_MIN = 5
DEPOSIT_MAX = 1000
WITHDRAW_MIN = 5
WITHDRAW_MAX = 5000

DERIV_URL = "wss://ws.derivws.com/websockets/v3?app_id=1089"

# ============ TELEGRAM ============
def send_telegram(message):
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": message})
        print("Telegram Sent:", message)
    except Exception as e:
        print("Telegram Error:", e)

def format_signal(side, pair, entry, sl, tp1, tp2):
    if side == "SELL":
        return f"🔴 SELL: {pair}\n🏁 ENTRY: {entry}\n🚫 SL: {sl}\n❗ TP1: {tp1}\n‼️ TP2: {tp2}"
    else:
        return f"🟢 BUY: {pair}\n🏁 ENTRY: {entry}\n🚫 SL: {sl}\n❗ TP1: {tp1}\n‼️ TP2: {tp2}"

# ============ STRATEGY - INSIDE CODE ONLY, NO SHOW FOR MESSAGE ============
# Logic: Sweep High/Low -> Displacement -> CE Entry -> TP1 / TP2
# This is simplified for bot. Real live uses candle data from Deriv.

def check_strategy(candles):
    """
    candles: list of dicts [{open, high, low, close}, ...]
    Returns: (side, entry, sl, tp1, tp2) or None
    """
    if len(candles) < 5:
        return None

    last = candles[-1]
    prev = candles[-2]
    sweep_high = max(c["high"] for c in candles[-5:-1])
    sweep_low = min(c["low"] for c in candles[-5:-1])
    ce_sell = sweep_high - (sweep_high - sweep_low) * 0.5  # CE 50%
    ce_buy = sweep_low + (sweep_high - sweep_low) * 0.5

    # SELL: Sweep High + Displacement Down + Price back to CE
    if last["high"] >= sweep_high and last["close"] < prev["close"] and last["close"] <= ce_sell:
        entry = round(ce_sell, 2)
        sl = round(sweep_high + 2, 2)
        tp1 = round(sweep_low + (sweep_high - sweep_low) * 0.3, 2)
        tp2 = round(sweep_low, 2)
        return ("SELL", entry, sl, tp1, tp2)

    # BUY: Sweep Low + Displacement Up + Price back to CE
    if last["low"] <= sweep_low and last["close"] > prev["close"] and last["close"] >= ce_buy:
        entry = round(ce_buy, 2)
        sl = round(sweep_low - 2, 2)
        tp1 = round(sweep_high - (sweep_high - sweep_low) * 0.3, 2)
        tp2 = round(sweep_high, 2)
        return ("BUY", entry, sl, tp1, tp2)

    return None

# ============ DERIV TRADING ============
async def trade_pair(pair):
    token = DERIV_TOKEN_DEMO if MODE == "Demo" else DERIV_TOKEN_REAL
    async with websockets.connect(DERIV_URL) as ws:
        # Authorize
        await ws.send(json.dumps({"authorize": token}))
        await ws.recv()

        # Get candles - 5m timeframe for entry
        await ws.send(json.dumps({
            "ticks_history": pair,
            "adjust_start_time": 1,
            "count": 20,
            "end": "latest",
            "granularity": 300,  # 5m = 300 seconds
            "style": "candles"
        }))
        data = json.loads(await ws.recv())
        candles = data.get("candles", [])
        if not candles:
            return

        result = check_strategy(candles)
        if not result:
            print(f"{pair}: WAIT")
            return

        side, entry, sl, tp1, tp2 = result
        msg = format_signal(side, pair, entry, sl, tp1, tp2)
        send_telegram(msg)

        # Buy contract - CALL = BUY / PUT = SELL for Rise/Fall
        contract = "CALL" if side == "BUY" else "PUT"
        await ws.send(json.dumps({
            "buy": 1,
            "price": AMOUNT,
            "parameters": {
                "amount": AMOUNT,
                "basis": "stake",
                "contract_type": contract,
                "currency": "USD",
                "duration": DURATION,
                "duration_unit": DURATION_UNIT,
                "symbol": pair
            }
        }))
        res = json.loads(await ws.recv())
        print(f"{pair} Trade Sent: {side} - {res}")

# ============ MAIN LOOP - STAY ACTIVE ============
async def main():
    print(f"GMS (Ometa) Bot Started - Mode: {MODE}")
    while True:
        for pair in PAIRS:
            try:
                await trade_pair(pair)
            except Exception as e:
                print(f"Error {pair}: {e}")
        # Check again every 60 seconds
        await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(main())
