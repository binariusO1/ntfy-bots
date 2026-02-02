import os
import time
import json
import requests
from datetime import datetime, time
import pytz
from ntfy_notifier import NtfyNotifier, NtfyConfig

WARSAW = pytz.timezone("Europe/Warsaw")
CONFIG_FILE = "config.txt"
start_sent_today = None

# -------------------------
# send_start_work_notification
# -------------------------
def send_start_work_notification():
    global start_sent_today
    now = datetime.now(WARSAW)
    today = now.date()

    if now.hour == 10 and now.minute == 0 and start_sent_today != today:
        notifier.send("Stock agent rozpoczął pracę o 10:00 💲")
        start_sent_today = today

# -------------------------
# LOAD CONFIG
# -------------------------
def load_config_file(file_path=CONFIG_FILE):
    config = {
        "NTFY_TOPIC": None,
        "NTFY_SERVER": "https://ntfy.sh",
        "CHECK_INTERVAL_SEC": 60,
        "STOCKS": {}
    }
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Config file not found: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key, value = key.strip(), value.strip()
                if key == "NTFY_TOPIC":
                    config["NTFY_TOPIC"] = value
                elif key == "NTFY_SERVER":
                    config["NTFY_SERVER"] = value
                elif key == "CHECK_INTERVAL_SEC":
                    # weź tylko część przed # i usuń spacje
                    clean_value = value.split("#")[0].strip()
                    config["CHECK_INTERVAL_SEC"] = int(clean_value)
            elif ";" in line:
                parts = line.split(";")
                symbol = parts[0].strip()
                if parts[1].strip().lower() == "range":
                    lower = float(parts[2].strip())
                    upper = float(parts[3].strip())
                    config["STOCKS"][symbol] = {"range": (lower, upper)}
                else:
                    threshold_up = float(
                        parts[1].strip()) if parts[1].strip() else None
                    threshold_down = float(parts[2].strip(
                    )) if len(parts) > 2 and parts[2].strip() else None
                    config["STOCKS"][symbol] = {}
                    if threshold_up is not None:
                        config["STOCKS"][symbol]["threshold_up"] = threshold_up
                    if threshold_down is not None:
                        config["STOCKS"][symbol][
                            "threshold_down"] = threshold_down
    if not config["NTFY_TOPIC"]:
        raise ValueError("NTFY_TOPIC must be set in config.txt")
    return config


# -------------------------
# FETCH STOCK PRICE
# -------------------------
def fetch_price(symbol: str) -> float:
    url = f"https://stooq.com/q/l/?s={symbol}&f=sd2t2ohlcv&h&e=csv"
    r = requests.get(url, timeout=10)
    r.raise_for_status()
    lines = r.text.strip().split("\n")
    if len(lines) < 2:
        raise ValueError(f"Brak danych dla symbolu {symbol}")
    data = lines[1].split(",")
    return float(data[6])  # 'Close' price


# -------------------------
# AGENT LOGIC
# -------------------------
def run_agent():
    send_start_work_notification()
    for symbol, rules in STOCKS.items():
        if symbol not in db:
            try:
                initial_price = fetch_price(symbol)
            except Exception as e:
                notifier.send(
                    f"⚠️ Błąd pobrania ceny przy inicjalizacji ({symbol}): {e}",
                    priority=3)
                continue
            db[symbol] = {
                "last_price": initial_price,
                "base_price": initial_price,
                "last_up_percent_alert": 0,
                "last_down_percent_alert": 0
            }

        entry = db[symbol]
        last_price = entry["last_price"]
        base_price = entry["base_price"]
        last_up_alert = entry.get("last_up_percent_alert", 0)
        last_down_alert = entry.get("last_down_percent_alert", 0)

        try:
            price = fetch_price(symbol)
            print(f"[{datetime.now()}] {symbol}: {price}")

            # --- procentowe zmiany od uruchomienia ---
            change_percent = ((price - base_price) / base_price) * 100

            # wzrost ceny
            up_threshold = int(change_percent)
            if up_threshold > last_up_alert:
                for pct in range(last_up_alert + 1, up_threshold + 1):
                    notifier.send(
                        f"📈 {symbol} wzrosło o {pct:.0f}% od uruchomienia\nCena: {price}",
                        priority=5,
                        tags="percent,up")
                entry["last_up_percent_alert"] = up_threshold

            # spadek ceny
            down_threshold = int(-change_percent)
            if down_threshold > last_down_alert:
                for pct in range(last_down_alert + 1, down_threshold + 1):
                    notifier.send(
                        f"📉 {symbol} spadło o {pct:.0f}% od uruchomienia\nCena: {price}",
                        priority=5,
                        tags="percent,down")
                entry["last_down_percent_alert"] = down_threshold

            # --- stare progi i range ---
            if "threshold_up" in rules and last_price is not None:
                if price >= rules["threshold_up"] and last_price < rules[
                        "threshold_up"]:
                    notifier.send(
                        f"📈 {symbol} przekroczył {rules['threshold_up']}\nCena: {price}",
                        priority=5,
                        tags="chart,warning")
            if "threshold_down" in rules and last_price is not None:
                if price <= rules["threshold_down"] and last_price > rules[
                        "threshold_down"]:
                    notifier.send(
                        f"📉 {symbol} spadł poniżej {rules['threshold_down']}\nCena: {price}",
                        priority=5,
                        tags="chart,warning")
            if "range" in rules and last_price is not None:
                lower, upper = rules["range"]
                if price < lower <= last_price:
                    notifier.send(
                        f"📉 {symbol} spadł poniżej dolnej granicy {lower}\nCena: {price}",
                        priority=5,
                        tags="chart,warning")
                elif price > upper >= last_price:
                    notifier.send(
                        f"📈 {symbol} przekroczył górną granicę {upper}\nCena: {price}",
                        priority=5,
                        tags="chart,warning")

            # zapisz ostatnią cenę
            entry["last_price"] = price
            db[symbol] = entry

        except Exception as e:
            notifier.send(f"⚠️ Błąd agenta ({symbol}): {e}",
                          priority=3,
                          tags="error")


# -------------------------
# MAIN
# -------------------------
config = load_config_file()
STOCKS = config["STOCKS"]
CHECK_INTERVAL_SEC = config["CHECK_INTERVAL_SEC"]
NTFY_TOPIC = config["NTFY_TOPIC"]
NTFY_SERVER = config["NTFY_SERVER"]

notifier = NtfyNotifier(
    NtfyConfig(
        topic=NTFY_TOPIC,
        server_url=NTFY_SERVER,
        default_title="Agent gieldowy",
        default_priority=3,
        rate_limit_seconds=CHECK_INTERVAL_SEC,
    ))

notifier.send("Stock agent started 🟢🔻💲")
