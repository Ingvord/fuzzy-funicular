import numpy as np


def volume_profile(df, step=20, value_area=0.7):
    """Fixed range volume profile (estimate): each bar's volume is spread evenly over its high-low range."""
    lo = np.floor(df.low.min() / step) * step
    hi = np.ceil(df.high.max() / step) * step
    edges = np.arange(lo, hi + step, step)
    vol = np.zeros(len(edges) - 1)
    for b in df.itertuples():
        overlap = np.clip(np.minimum(edges[1:], b.high) - np.maximum(edges[:-1], b.low), 0, None)
        if overlap.sum() > 0:
            vol += b.volume * overlap / overlap.sum()
    poc = int(vol.argmax())
    a = b_ = poc
    total = vol[poc]
    while total < value_area * vol.sum():
        down = vol[a - 1] if a > 0 else -1
        up = vol[b_ + 1] if b_ < len(vol) - 1 else -1
        if up >= down:
            b_ += 1
            total += up
        else:
            a -= 1
            total += down
    mid = edges[:-1] + step / 2
    return dict(poc=mid[poc], val=edges[a], vah=edges[b_ + 1], mid=mid, vol=vol)


def nodes(profile, n=5, gap=200):
    """The n heaviest bins at least `gap` apart."""
    out = []
    for i in profile["vol"].argsort()[::-1]:
        p = profile["mid"][i]
        if all(abs(p - q) >= gap for q, _ in out):
            out.append((p, profile["vol"][i]))
        if len(out) == n:
            break
    return out
