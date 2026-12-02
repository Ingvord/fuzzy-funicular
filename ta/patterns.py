from ta.indicators import atr, rsi


def pivots(df, k=3):
    """Fractal pivots: k lower highs / higher lows on each side. Returns [(index, 'H'|'L', price)]."""
    out = []
    for i in range(k, len(df) - k):
        h, l = df.high.iloc[i], df.low.iloc[i]
        if h > df.high.iloc[i - k:i].max() and h > df.high.iloc[i + 1:i + k + 1].max():
            out.append((i, "H", h))
        if l < df.low.iloc[i - k:i].min() and l < df.low.iloc[i + 1:i + k + 1].min():
            out.append((i, "L", l))
    return out


def engulfing(df):
    """Body engulfing signals with size, volume and wick grading. Pass closed bars only."""
    a, r = atr(df), rsi(df.close)
    avg_vol = df.volume.rolling(20).mean().shift()
    out = []
    for i in range(1, len(df)):
        p, c = df.iloc[i - 1], df.iloc[i]
        bt, bb = max(c.open, c.close), min(c.open, c.close)
        pt, pb = max(p.open, p.close), min(p.open, p.close)
        opposite = (c.close - c.open) * (p.close - p.open) < 0
        # Perp bars open at the prior close, so allow a 0.5 USDT tolerance on the shared edge.
        if opposite and bt >= pt - 0.5 and bb <= pb + 0.5 and (bt - bb) > (pt - pb):
            out.append(dict(i=i, side="bull" if c.close > c.open else "bear",
                            body_atr=(bt - bb) / a.iloc[i], vol_x=c.volume / avg_vol.iloc[i],
                            wicks=bool(c.high >= p.high and c.low <= p.low), rsi=r.iloc[i],
                            high=c.high, low=c.low, close=c.close))
    return out
