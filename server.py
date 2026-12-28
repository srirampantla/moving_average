import os
import pandas as pd
import yfinance as yf
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("weekly-ma", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))


def weekly_closes(symbol, weeks):
    # NSE symbols on Yahoo end with .NS, for example RELIANCE.NS
    ticker = symbol.upper()
    if not ticker.endswith(".NS"):
        ticker += ".NS"
    years = int(weeks / 52) + 2
    df = yf.download(ticker, period=f"{years}y", interval="1wk",
                     auto_adjust=True, progress=False)
    if df.empty:
        return None
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    return close.dropna()


def compute(close, weeks):
    used = close.tail(weeks)
    warning = None
    if len(used) < weeks:
        warning = f"Only {len(used)} weeks of data were available, not {weeks}."
    sma = used.mean()
    alpha = 2 / (weeks + 1)
    ema = used.iloc[:weeks].mean() if len(used) >= weeks else used.mean()
    for price in used.iloc[1:]:
        ema = alpha * price + (1 - alpha) * ema
    last = used.iloc[-1]
    return {
        "as_of": str(used.index[-1].date()),
        "weeks_used": int(len(used)),
        "last_weekly_close": round(float(last), 2),
        "sma": round(float(sma), 2),
        "ema": round(float(ema), 2),
        "pct_from_sma": round(float((last / sma - 1) * 100), 2),
        "warning": warning,
    }


@mcp.tool()
def get_weekly_moving_average(symbol: str, weeks: int = 200) -> dict:
    """Weekly simple and exponential moving average for one NSE stock."""
    close = weekly_closes(symbol, weeks)
    if close is None:
        return {"error": f"No data found for {symbol}."}
    return compute(close, weeks)


@mcp.tool()
def screen_below_weekly_ma(symbols: list[str], weeks: int = 200) -> list:
    """From a list of NSE symbols, return those whose latest weekly close is below their weekly simple average."""
    hits = []
    for s in symbols:
        close = weekly_closes(s, weeks)
        if close is None or len(close) < weeks:
            continue
        r = compute(close, weeks)
        if r["pct_from_sma"] < 0:
            hits.append({"symbol": s.upper(), **r})
    return sorted(hits, key=lambda x: x["pct_from_sma"])


if __name__ == "__main__":
    mcp.run(transport="streamable-http")