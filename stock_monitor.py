"""
Stock Stop-Loss Monitor (Paper Trading by Default)

Purpose:
- Monitor a list of stock positions from a CSV file.
- If a stock's current price drops more than a chosen threshold (default 20%)
  from a reference price (example: average buy price), trigger a SELL action.
- By default, this program runs in PAPER mode, meaning it does NOT place real trades.
  It only prints "PAPER SELL" and logs the action.

Inputs:
- portfolio.csv file with columns:
  ticker,shares,reference_price
  Example row:
  AAPL,5,200.00

Outputs:
- Console status updates for each check.
- trades_log.csv that records each check and any SELL actions.

Disclaimer:
- This is an educational risk-monitoring example, not financial advice.
- Real trading requires a broker API and careful review of compliance, fees, and risk.
"""

import csv
import time
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

# NOTE: If your IDE does not have yfinance installed, run:
# pip install yfinance
import yfinance as yf


# -----------------------------
# Data model for a single position
# -----------------------------
@dataclass
class Position:
    ticker: str
    shares: float
    reference_price: float


# -----------------------------
# Configuration settings
# -----------------------------
@dataclass
class Config:
    threshold_percent: float = 20.0          # Sell if drop is >= 20%
    check_interval_seconds: int = 60         # Check every 60 seconds
    mode: str = "PAPER"                      # "PAPER" or "LIVE" (LIVE not implemented here)
    portfolio_path: str = "portfolio.csv"
    log_path: str = "trades_log.csv"


# -----------------------------
# File loading: read portfolio positions from CSV
# -----------------------------
def load_portfolio(portfolio_path: str) -> List[Position]:
    """
    Load positions from a CSV file.
    Expected columns: ticker, shares, reference_price
    """
    positions: List[Position] = []

    with open(portfolio_path, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Basic validation and safe parsing
            ticker = (row.get("ticker") or "").strip().upper()
            shares_raw = (row.get("shares") or "").strip()
            ref_raw = (row.get("reference_price") or "").strip()

            if not ticker:
                print("Skipping row with missing ticker:", row)
                continue

            try:
                shares = float(shares_raw)
                reference_price = float(ref_raw)
            except ValueError:
                print(f"Skipping {ticker}: shares/reference_price not numeric -> {row}")
                continue

            if shares <= 0 or reference_price <= 0:
                print(f"Skipping {ticker}: shares/reference_price must be > 0 -> {row}")
                continue

            positions.append(Position(ticker=ticker, shares=shares, reference_price=reference_price))

    return positions


# -----------------------------
# Market data: get latest price
# -----------------------------
def get_latest_price(ticker: str) -> Optional[float]:
    """
    Fetch the latest available price for a ticker using yfinance.
    Returns:
      - float price if available
      - None if data is missing/unavailable
    """
    try:
        # Using 1-day data with short interval is usually enough for "latest" price in an educational demo
        data = yf.download(ticker, period="1d", interval="1m", progress=False)

        # If data is empty, return None safely (prevents IndexError)
        if data is None or data.empty:
            return None

        # yfinance returns a dataframe with "Close" column (often MultiIndex in some cases)
        # We safely handle both normal and multi-index shapes.
        if "Close" in data.columns:
            latest_close = data["Close"].iloc[-1]
            # latest_close could be a scalar or series; convert to float carefully
            return float(latest_close)
        else:
            return None

    except Exception:
        # Any network/API parsing problem returns None so the program does not crash
        return None


# -----------------------------
# Math helpers
# -----------------------------
def calc_percent_change(reference_price: float, current_price: float) -> float:
    """
    Return percent change from reference to current.
    Example: reference 200, current 150 -> (150-200)/200 * 100 = -25%
    """
    return ((current_price - reference_price) / reference_price) * 100.0


def decide_action(drop_percent: float, threshold_percent: float) -> str:
    """
    Decide whether to HOLD or SELL.
    drop_percent is negative when price is below reference.
    If drop_percent <= -threshold_percent, we SELL.
    """
    if drop_percent <= (-threshold_percent):
        return "SELL"
    return "HOLD"


# -----------------------------
# Logging: append results to a CSV log file
# -----------------------------
def ensure_log_has_header(log_path: str) -> None:
    """
    Create log file with header if it does not exist or is empty.
    """
    try:
        with open(log_path, mode="r", encoding="utf-8") as f:
            has_content = f.read(1) != ""
    except FileNotFoundError:
        has_content = False

    if not has_content:
        with open(log_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "ticker", "shares", "reference_price", "current_price", "pct_change", "action", "note"])


def log_event(log_path: str, position: Position, current_price: Optional[float], pct_change: Optional[float], action: str, note: str) -> None:
    """
    Append a single check/action record to the log file.
    """
    timestamp = datetime.now().isoformat(timespec="seconds")

    with open(log_path, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            timestamp,
            position.ticker,
            position.shares,
            f"{position.reference_price:.4f}",
            "" if current_price is None else f"{current_price:.4f}",
            "" if pct_change is None else f"{pct_change:.4f}",
            action,
            note
        ])


# -----------------------------
# Trade execution (safe by default)
# -----------------------------
def execute_sell(position: Position, mode: str) -> bool:
    """
    Execute a SELL.
    - In PAPER mode: do not place real trades, only simulate.
    - In LIVE mode: you would connect to a broker API (not implemented here for safety).
    """
    if mode.upper() == "PAPER":
        print(f"[PAPER SELL] {position.ticker} shares={position.shares}")
        return True

    # LIVE mode is intentionally not implemented in this educational submission.
    # You would add a broker integration here (Alpaca, IBKR, etc.) and confirm orders.
    print("[LIVE MODE NOT IMPLEMENTED] No order placed.")
    return False


# -----------------------------
# Main monitoring loop
# -----------------------------
def run_monitor(config: Config) -> None:
    """
    Main program loop:
    - Load portfolio
    - Repeatedly fetch prices
    - Trigger SELL if drop exceeds threshold
    - Log every check
    """
    ensure_log_has_header(config.log_path)

    positions = load_portfolio(config.portfolio_path)
    if not positions:
        print("No valid positions found. Check your portfolio.csv file.")
        return

    print("Starting Stock Stop-Loss Monitor")
    print(f"Mode={config.mode} | Threshold={config.threshold_percent}% | Interval={config.check_interval_seconds}s")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            for pos in positions:
                current_price = get_latest_price(pos.ticker)

                # If we cannot fetch a price, log an error and continue
                if current_price is None:
                    print(f"[ERROR] {pos.ticker}: price unavailable")
                    log_event(config.log_path, pos, None, None, "ERROR", "Price unavailable")
                    continue

                pct_change = calc_percent_change(pos.reference_price, current_price)
                action = decide_action(pct_change, config.threshold_percent)

                # Print status for transparency
                print(f"{pos.ticker}: ref={pos.reference_price:.2f} current={current_price:.2f} change={pct_change:.2f}% -> {action}")

                # If SELL, execute (paper by default)
                if action == "SELL":
                    ok = execute_sell(pos, config.mode)
                    note = "Sell triggered" if ok else "Sell failed / not executed"
                    log_event(config.log_path, pos, current_price, pct_change, action, note)
                else:
                    log_event(config.log_path, pos, current_price, pct_change, action, "No action")

            print("-" * 60)
            time.sleep(config.check_interval_seconds)

    except KeyboardInterrupt:
        print("\nMonitor stopped by user.")


def main():
    """
    Entry point.
    You can edit these values as needed.
    """
    config = Config(
        threshold_percent=20.0,
        check_interval_seconds=60,
        mode="PAPER",
        portfolio_path="portfolio.csv",
        log_path="trades_log.csv"
    )
    run_monitor(config)


if __name__ == "__main__":
    main()
