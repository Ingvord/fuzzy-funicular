import sys; sys.path[:0]=["data","."]
import pandas as pd
from ta.patterns import engulfing
d=pd.read_csv("data/BTCUSDT_15m.csv",parse_dates=["datetime"]); d=d.iloc[:-1].reset_index(drop=True)
t=d.datetime.dt.tz_convert("Europe/Berlin")
u=((d.datetime-pd.Timestamp("1970-01-01",tz="UTC")).dt.total_seconds()).astype(int)
for e in engulfing(d):
    i=e["i"]
    if t[i].strftime("%d")!="03" or e["vol_x"]<1.4: continue
    s=1 if e["side"]=="bull" else -1; en=d.close[i]; stop=d.low[i] if s==1 else d.high[i]; R=abs(en-stop); tg=en+2*R*s; out=None
    for k in range(i+1,len(d)):
        if (d.low[k]<=stop if s==1 else d.high[k]>=stop): out=("stop",k);break
        if (d.high[k]>=tg if s==1 else d.low[k]<=tg): out=("2R",k);break
    fee=(en*0.001+(tg if out and out[0]=="2R" else stop)*(0.00036 if out and out[0]=="2R" else 0.001))/R
    gross=2 if out[0]=="2R" else -1
    print(t[i].strftime("%H:%M"),e["side"],"vol",round(e["vol_x"],2),"body/ATR",round(e["body_atr"],2),"entry",en,"stop",stop,"tg",round(tg),"->",out[0],t[out[1]].strftime("%H:%M"),"R",round(R),"net R",round(gross-fee,2),"USD@0.1",round((gross-fee)*R*0.1),"u",u[i]+900,u[out[1]])
