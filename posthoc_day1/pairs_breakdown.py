# 事後檢查（未事先登記）：2,442 組配對依兩分身持股是否相同、第 1 天／之後拆開。用法：python3 pairs_breakdown.py <資料包根目錄>
import sys, pandas as pd, numpy as np
P=sys.argv[1]+'/study1/decisions/'
d=pd.read_csv(P+'decisions.csv'); s=pd.read_csv(P+'sims.csv')
d=d[d.cell=='formal/main']; s=s[(s.cell=='formal/main')&(s.dropped==0)].set_index('file')
rows=[]
for (f,day,mem),g in d[d.file.isin(s.index)].assign(m=lambda x:x.twin.str[2:]).groupby(['file','day','m']):
    h={t[0]:x.set_index('stock') for t,x in g.groupby('twin')}
    if len(h)<2: continue
    A,B=h['A'],h['B']; same=set(A.index)==set(B.index)
    for k in A.index.intersection(B.index):
        c=s.loc[f,'coin_'+k]
        col=lambda c:'gain_if_high_cost' if c==1 else 'gain_if_low_cost'
        ga,gb=A.loc[k,col(c)],B.loc[k,col(-c)]
        sa,sb=A.loc[k,'action']=='sell',B.loc[k,'action']=='sell'
        rows.append((f,mem,day,same,ga,gb,sa,sb))
r=pd.DataFrame(rows,columns='f mem day same ga gb sa sb'.split())
print(len(r),'mem',r.mem.value_counts().to_dict(),'same-sign',(r.ga==r.gb).sum())
def rep(n,x):
    one=x[x.sa!=x.sb]; w=(np.where(one.sa,one.ga,one.gb)==1).sum(); print(n,len(x),'one',len(one),'gain',w,'loss',len(one)-w,'OR',round(w/(len(one)-w),2),'share',round(w/len(one),3), 'clusters',one.f.nunique()); return w,len(one)-w
for n,x in [('all',r),('same holdings',r[r.same]),('diff',r[~r.same]),('day1',r[r.day==r.day.min()])]: rep(n,x)
# cluster bootstrap over sims, same-holdings subset
x=r[r.same&(r.sa!=r.sb)].copy(); x['w']=np.where(x.sa,x.ga,x.gb)==1
g=x.groupby('f').w.agg(['sum','count']).to_numpy(float); rng=np.random.default_rng(1)
i=rng.integers(0,len(g),(5000,len(g))); W=g[i].sum(1); o=W[:,0]/(W[:,1]-W[:,0]); print('same-holdings OR cluster boot95',np.percentile(o,[2.5,97.5]).round(2))
print('--- 拿掉第一天 ---')
d1=r.day.min(); late=r[r.day>d1]
rep('day>1 all',late); rep('day>1 same',late[late.same]); rep('day>1 diff',late[~late.same])
x=late[late.sa!=late.sb].copy(); x['w']=np.where(x.sa,x.ga,x.gb)==1
g=x.groupby('f').w.agg(['sum','count']).to_numpy(float); rng=np.random.default_rng(1)
W=g[rng.integers(0,len(g),(20000,len(g)))].sum(1); print('day>1 OR cluster boot95',np.percentile(W[:,0]/(W[:,1]-W[:,0]),[2.5,97.5]).round(2))
# 以模擬為單位的 DE（記憶開；有賣出且持有至少 2 檔的日子；兩分身合併計數），全部天數 vs 拿掉第一天
from scipy.stats import t as T
m=d[d.file.isin(s.index)&d.twin.str.endswith('_mem')].copy()
c=m.apply(lambda z:s.loc[z.file,'coin_'+z.stock]*(1 if z.twin[0]=='A' else -1),axis=1)
m['g']=np.where(c==1,m.gain_if_high_cost,m.gain_if_low_cost); m['sell']=(m.action=='sell').astype(int)
k=m.groupby(['file','twin','day']).sell.agg(['sum','count']); k=k[(k['sum']>0)&(k['count']>=2)]
m=m.set_index(['file','twin','day']).loc[lambda z:z.index.isin(k.index)].reset_index()
for n,q in (('全部',m),('拿掉第一天',m[m.day>1]),('只看第一天',m[m.day==1])):
    a=q.groupby(['file','g']).sell.mean().unstack().dropna(); v=a[1]-a[0]; h=T.ppf(.975,len(v)-1)*v.std()/len(v)**.5
    print(n,'DE n',len(v),'mean',round(v.mean(),3),'CI',round(v.mean()-h,3),round(v.mean()+h,3))
