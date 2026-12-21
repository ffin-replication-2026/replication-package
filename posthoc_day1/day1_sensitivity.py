# 事後敏感度分析（未事先登記）：排除某個交易日的計數後，重算研究一合併 DE 與隨機化檢定。
# 用法：python3 day1_sensitivity.py <replication-package 路徑>。規則同 v3_verify.py：分身當天有賣出且持有至少 2 檔才計數；
# 兩分身合併計數；每次模擬取記憶開、關 DE 的平均；決策固定，重抽硬幣。只排除計數，不改變後續持股。
import sys, itertools, numpy as np, pandas as pd
from scipy.stats import t as T
P=sys.argv[1]+'/study1/decisions/'
s=pd.read_csv(P+'sims.csv'); s=s[(s.cell=='formal/main')&(s.dropped==0)].reset_index(drop=True)
d=pd.read_csv(P+'decisions.csv'); d=d[(d.cell=='formal/main')&d.file.isin(s.file)].copy()
d['sell']=(d.action=='sell').astype(int); g=d.groupby(['file','twin','day']).sell
d=d[(g.transform('sum')>0)&(g.transform('count')>=2)]
C=np.array(list(itertools.product((-1,1),repeat=4))); idx={tuple(c):i for i,c in enumerate(C)}
obs_c=np.array([idx[tuple(r)] for r in s[['coin_A','coin_B','coin_C','coin_D']].to_numpy()]); N=len(s)
def table(q):   # V[模擬, 16 種硬幣] = DE；算不出為 nan
    V=np.full((N,16),np.nan); si=q.file.map({f:i for i,f in enumerate(s.file)}).to_numpy()
    k=q.stock.map(dict(A=0,B=1,C=2,D=3)).to_numpy(); sg=np.where(q.twin.str[0]=='A',1,-1); y=q.sell.to_numpy()
    hi,lo=q.gain_if_high_cost.to_numpy(),q.gain_if_low_cost.to_numpy()
    for j,c in enumerate(C):
        G=np.where(sg*c[k]==1,hi,lo); b=lambda w:np.bincount(si,w,minlength=N).astype(float)
        with np.errstate(all='ignore'): V[:,j]=b(G*y)/b(G)-b((1-G)*y)/b(1-G)
    return V
def run(q,mks=('mem','nomem'),B=200000,seed=20261220):
    V=np.mean([table(q[q.twin.str.endswith('_'+m)]) for m in mks],axis=0); x=V[np.arange(N),obs_c]; keep=~np.isnan(x); v=x[keep]
    n=len(v); m=v.mean(); h=T.ppf(.975,n-1)*v.std(ddof=1)/n**.5; rng=np.random.default_rng(seed)
    nul=np.nanmean(V[keep][np.arange(n),rng.integers(0,16,(B,n))],axis=1); p=((abs(nul)>=abs(m)-1e-12).sum()+1)/(B+1)
    return x,f'DE {m:+.4f} [{m-h:+.3f},{m+h:+.3f}] n={n} p={p:.4f}'
full,r=run(d); print('全部',r); only,r=run(d[d.day==1]); print('只計第1天',r); ex,r=run(d[d.day>1]); print('排除第1天',r)
for m in ('mem','nomem'): print('排除第1天',m,run(d[d.day>1],(m,))[1])
k=~np.isnan(ex); a=full[k&~np.isnan(full)]; print('同一批模擬保留第1天',len(a),round(a.mean(),4),'；排除後算不出者原始 DE',(~k&~np.isnan(full)).sum(),round(full[~k&~np.isnan(full)].mean(),4))
for t in range(2,21): print('排除第%d天'%t,run(d[d.day!=t],B=20000)[1])
