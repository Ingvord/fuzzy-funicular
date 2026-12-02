"""Bybit v5 public kline fetcher (linear perpetuals). Times are UTC."""
import datetime as dt
import json
import urllib.request
import pandas as pd

URL = "https://api.bybit.com/v5/market/kline"


def get_bybit_data(symbol, start_date=None, end_date=None, interval="5", bars=None):
    ms = lambda d: int(d.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    start = ms(start_date) if start_date else None
    end = ms(end_date) if end_date else None
    rows = []
    while True:
        q = f"category=linear&symbol={symbol}&interval={interval}&limit=1000"
        if bars and not start:
            q = q.replace("limit=1000", f"limit={min(bars, 1000)}")
        if start:
            q += f"&start={start}"
        if end:
            q += f"&end={end}"
        with urllib.request.urlopen(f"{URL}?{q}", timeout=20) as r:
            res = json.load(r)
        if res["retCode"] != 0:
            raise RuntimeError(res["retMsg"])
        chunk = res["result"]["list"]
        rows += chunk
        if len(chunk) < 1000 or not start:
            break
        end = int(chunk[-1][0]) - 1
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close", "volume", "turnover"]).astype(float)
    df = df.drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    df.insert(0, "datetime", pd.to_datetime(df.pop("ts"), unit="ms", utc=True))
    return df
