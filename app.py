# Evol Int Ent Live Analyser

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import requests
import pandas as pd
import uvicorn

app = FastAPI(title="DataPulse", description="Stock Analytics Dashboard API")

# Using Alpha Vantage free tier
# Get a free key at: https://www.alphavantage.co/support/#api-key
API_KEY = "KWH7VB49JGDK599N"  # Replace with your free API key
BASE_URL = "https://www.alphavantage.co/query"


def get_stock_data(symbol: str = "IBM"):
    """Fetch daily stock data and compute analytics with Pandas."""
    params = {
        "function": "TIME_SERIES_DAILY",
        "symbol": symbol,
        "outputsize": "compact",
        "apikey": API_KEY,
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=10)
        data = response.json()

        warning = None
        if "Time Series (Daily)" not in data:
            warning = "API limit reached or invalid symbol."
            return None, warning

        ts = data["Time Series (Daily)"]
        df = pd.DataFrame.from_dict(ts, orient="index")
        df.index = pd.to_datetime(df.index)
        df = df.sort_index()
        df.columns = ["open", "high", "low", "close", "volume"]
        df = df.astype(float)

        # Pandas analytics
        df["ma7"] = df["close"].rolling(window=7).mean()
        df["ma20"] = df["close"].rolling(window=20).mean()
        df["pct_change"] = df["close"].pct_change() * 100
        df["volatility"] = df["pct_change"].rolling(window=10).std()

        # Last 60 days
        df = df.tail(60)

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        summary = {
            "symbol": symbol.upper(),
            "price": round(latest["close"], 2),
            "change": round(latest["close"] - prev["close"], 2),
            "change_pct": round(latest["pct_change"], 2),
            "volume": int(latest["volume"]),
            "high": round(latest["high"], 2),
            "low": round(latest["low"], 2),
            "ma7": round(latest["ma7"], 2) if not pd.isna(latest["ma7"]) else None,
            "ma20": round(latest["ma20"], 2) if not pd.isna(latest["ma20"]) else None,
            "volatility": round(latest["volatility"], 2) if not pd.isna(latest["volatility"]) else None,
        }

        chart_data = {
            "dates": df.index.strftime("%Y-%m-%d").tolist(),
            "close": df["close"].round(2).tolist(),
            "ma7": df["ma7"].round(2).fillna("null").tolist(),
            "ma20": df["ma20"].round(2).fillna("null").tolist(),
            "volume": df["volume"].astype(int).tolist(),
            "pct_change": df["pct_change"].round(2).fillna(0).tolist(),
        }

        return {"summary": summary, "chart": chart_data}, warning

    except Exception as e:
        return None, str(e)


@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = Path(__file__).parent / "templates" / "index.html"
    return HTMLResponse(content=html_path.read_text())


@app.get("/api/stock")
async def stock_api(symbol: str = Query(default="IBM", min_length=1, max_length=6)):
    symbol = symbol.upper()
    data, warning = get_stock_data(symbol)

    if data is None:
        raise HTTPException(status_code=400, detail=warning or "Failed to fetch data.")

    if warning:
        data["warning"] = warning

    return data


if __name__ == "__main__":
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)