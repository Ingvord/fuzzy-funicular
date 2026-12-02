import numpy as np
import pandas as pd


def rma(s, n):
    """Wilder smoothing, seeded with an SMA like TradingView."""
    v = s.to_numpy(dtype=float)
    out = np.full(len(v), np.nan)
    first = int(np.argmax(~np.isnan(v)))
    seed = first + n - 1
    if seed >= len(v):
        return pd.Series(out, index=s.index)
    out[seed] = v[first:seed + 1].mean()
    for i in range(seed + 1, len(v)):
        out[i] = (out[i - 1] * (n - 1) + v[i]) / n
    return pd.Series(out, index=s.index)


def rsi(close, n=14):
    d = close.diff()
    up, down = rma(d.clip(lower=0), n), rma((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / down)


def true_range(df):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    tr.iloc[0] = np.nan
    return tr


def atr(df, n=14):
    return rma(true_range(df), n)


def adx(df, n=14):
    up, down = df.high.diff(), -df.low.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    plus.iloc[0] = minus.iloc[0] = np.nan
    a = atr(df, n)
    pdi, mdi = 100 * rma(plus, n) / a, 100 * rma(minus, n) / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return rma(dx, n), pdi, mdi


def ema(s, n):
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def sma(s, n):
    return s.rolling(n).mean()
