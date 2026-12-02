import datetime as dt
import sys
sys.path.insert(0, "data")
from bybit import get_bybit_data

for iv, name, n in (("60", "1h", 300), ("15", "15m", 200), ("5", "5m", 150)):
    df = get_bybit_data("BTCUSDT", interval=iv, bars=n)
    path = f"data/BTCUSDT_{name}.csv"
    df.to_csv(path, index=False)
    print(path, len(df), df.datetime.iloc[0], "->", df.datetime.iloc[-1])
