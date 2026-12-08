import pandas as pd,sys
sys.path.insert(0,'.')
from ta.indicators import *; from ta.patterns import *; from ta.profile import volume_profile
def load(n,m):
    d=pd.read_csv(f'data/BTCUSDT_{n}.csv',parse_dates=['datetime'])
    d=d[d.datetime+pd.Timedelta(minutes=m)<=pd.Timestamp.now(tz='UTC')].reset_index(drop=True)
    d['t']=d.datetime.dt.tz_convert('Europe/Berlin'); d['rsi']=rsi(d.close); d['atr']=atr(d)
    d['vx']=d.volume/d.volume.rolling(20).mean().shift(); d['adx'],d['pdi'],d['mdi']=adx(d); return d
q=load('15m',15)
x=q[(q.t>='2026-12-04 07:00')&(q.t<='2026-12-04 17:30')]
for r in x.itertuples(): print(r.t.strftime('%H:%M'),f'{r.open:.0f} {r.high:.0f} {r.low:.0f} {r.close:.0f} v{r.vx:.1f} r{r.rsi:.0f}')
print('ENG')
for s in engulfing(q):
    t=q.t[s['i']]
    if t>=pd.Timestamp('2026-12-04 07:00',tz='Europe/Berlin'): print(t.strftime('%H:%M'),s['side'],round(s['body_atr'],2),round(s['vol_x'],2),s['wicks'],round(s['rsi']),s['close'])
print('PIV low pre',q[(q.t>='2026-12-03 20:00')&(q.t<'2026-12-04 09:15')].nsmallest(6,'low')[['t','low','rsi']].to_string())
h=load('1h',60); h['e200']=ema(h.close,200); h['e20']=ema(h.close,20)
print(h.tail(12)[['t','close','low','high','rsi','adx','pdi','mdi','e20','e200']].to_string())
for n,a,b in (('base 02-09:15','02:00','09:15'),('drop','02:00','09:30'),('rally 09:15-14:30','09:15','14:30')):
    s=q[(q.t>=f'2026-12-04 {a}')&(q.t<=f'2026-12-04 {b}')]; p=volume_profile(s,20); print(n,p['poc'],p['val'],p['vah'],s.high.max(),s.low.min())
print('=== SIM')
f=load('5m',5)
def sim(name,sig,side,entry,stop,tgt=None,market=False):
    i=q.index[q.t==pd.Timestamp('2026-12-04 '+sig,tz='Europe/Berlin')][0]
    close_t=q.t[i]+pd.Timedelta(minutes=15); s=1 if side=='L' else -1
    risk=abs(entry-stop); tg=tgt or entry+s*2*risk
    after=f[f.t>=close_t]; fill=close_t if market else None; mfe=mae=0
    for b in after.itertuples():
        if fill is None:
            if (b.low<=entry if s==1 else b.high>=entry): fill=b.t
            else: continue
        adv=(entry-b.low) if s==1 else (b.high-entry); fav=(b.high-entry) if s==1 else (entry-b.low)
        mae=max(mae,adv); ex=None
        if adv>=risk: ex,how,fx=stop,'stop',0.001
        elif b.t>fill and (b.high>=tg if s==1 else b.low<=tg): ex,how,fx=tg,'target',0.00036
        if ex is None: mfe=max(mfe,fav)
        else: break
    if fill is None: print(name,'NOT FILLED',round(entry),'closest',after.low.min() if s==1 else after.high.max()); return
    if ex is None: ex,how,fx=f.close.iloc[-1],'open',0.001
    fee=(entry*(0.001 if market else 0.00036)+ex*fx)*0.1
    net=s*(ex-entry)*0.1-fee
    print(f"{name} {side} e{entry:.0f} s{stop:.0f} t{tg:.0f} fill {fill:%H:%M} {how} {b.t:%H:%M} ex{ex:.0f} net{net:.1f} R{net/(risk*0.1+(entry*(0.001 if market else .00036)+stop*.001)*.1):.2f} mae{mae:.0f} mfe{mfe:.0f}")
for sig in ['07:30','07:45','09:30','11:15','16:00']:
    i=q.index[q.t==pd.Timestamp('2026-12-04 '+sig,tz='Europe/Berlin')][0]; c=q.iloc[i-1]; g=q.iloc[i]
    side='L' if g.close>g.open else 'S'
    stop=c.low*0.999 if side=='L' else c.high*1.001
    if side=='L': stop=min(c.low,g.low)*0.999
    else: stop=max(c.high,g.high)*1.001
    sim(sig+' mid',sig,side,(c.open+c.close)/2,stop); sim(sig+' mkt',sig,side,g.close,stop,market=True)
print('--two trade plan')
sim('L1 limit consumed open','09:30','L',50552,49980,52050)
sim('L1 mkt','09:30','L',50739,49980,52050,market=True)
sim('S2 mid','14:45','S',52290,52894,51090)
sim('S2 mid 2R','14:45','S',52290,52894)
sim('S2 tight','14:45','S',52290,52540,51090)
print(f[(f.t>='2026-12-04 09:30')&(f.t<='2026-12-04 11:30')][['t','open','high','low','close']].to_string(index=False))
print(f[(f.t>='2026-12-04 13:25')&(f.t<='2026-12-04 15:20')][['t','open','high','low','close']].to_string(index=False))
print('last',f.t.iloc[-1],f.close.iloc[-1],'min after 15:00',f[f.t>='2026-12-04 15:00'].low.min())
