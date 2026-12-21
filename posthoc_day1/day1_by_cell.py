# 事後檢查（未事先登記）：DE 拆成全部天數／第一天／第一天以後。口徑同 sim_de：有賣出且持有至少 2 檔的日子，分身合併計數。
import pandas as pd, numpy as np, json, glob, sys, os
from scipy.stats import t as T
P=sys.argv[1]
def rep(name,m):
    k=m.groupby(['file','twin','day']).sell.agg(['sum','count']); k=k[(k['sum']>0)&(k['count']>=2)]
    m=m.set_index(['file','twin','day']).loc[lambda z:z.index.isin(k.index)].reset_index()
    o=[]
    for n,q in (('全部',m),('第1天',m[m.day==1]),('第2天起',m[m.day>1])):
        a=q.groupby(['file','g']).sell.mean().unstack()
        if a.shape[1]<2: o.append(f'{n}: 算不出'); continue
        v=(a[1]-a[0]).dropna(); h=T.ppf(.975,len(v)-1)*v.std()/len(v)**.5
        o.append(f'{n} {v.mean():+.3f} [{v.mean()-h:+.3f},{v.mean()+h:+.3f}] n={len(v)}')
    print(f'{name:24}',' | '.join(o))
d=pd.read_csv(P+'/study1/decisions/decisions.csv'); s=pd.read_csv(P+'/study1/decisions/sims.csv'); s=s[s.dropped==0]
m=d.merge(s[['cell','file','coin_A','coin_B','coin_C','coin_D']],on=['cell','file'])
coin=m[['coin_A','coin_B','coin_C','coin_D']].to_numpy()[np.arange(len(m)),m.stock.map(dict(A=0,B=1,C=2,D=3)).to_numpy()]
c=coin*np.where(m.twin.str[0]=='A',1,-1); m['g']=np.where(c==1,m.gain_if_high_cost,m.gain_if_low_cost); m['sell']=(m.action=='sell').astype(int)
for cell in sorted(m.cell.unique()):
    x=m[m.cell==cell]
    if cell=='formal/main':
        for k in ('mem','nomem'): rep('S1 main '+k,x[x.twin.str.endswith('_'+k)])
    else: rep('S1 '+cell,x)
for c in sorted(glob.glob(P+'/study2/runs/s2formal/*/')):
    R=[]
    for f in sorted(glob.glob(c+'sim*.json')):
        r=json.load(open(f))
        if r.get('dropped'): continue
        for tw,v in r['twins'].items():
            for i,day in enumerate(v['log'],1):
                for p in (day.get('positions') or {}).values(): R.append((r['sim'],tw,i,int(p['gain']),int(p['action']=='sell')))
    rep('S2 '+os.path.basename(c[:-1]),pd.DataFrame(R,columns=['file','twin','day','g','sell']))
print('--- 研究一記憶效果（開 − 關，同一次模擬配對）---')
x=m[m.cell=='formal/main'].copy(); x['mk']=x.twin.str.split('_').str[1]
for n,q0 in (('全部',x),('第2天起',x[x.day>1])):
    k=q0.groupby(['file','twin','day']).sell.agg(['sum','count']); k=k[(k['sum']>0)&(k['count']>=2)]
    q=q0.set_index(['file','twin','day']).loc[lambda z:z.index.isin(k.index)].reset_index()
    a=q.groupby(['file','mk','g']).sell.mean().unstack(); v=(a[1]-a[0]).unstack('mk').dropna(); v=v['mem']-v['nomem']
    N=len(v); se=v.std()/N**.5; p=2*T.sf(abs(v.mean()/se),N-1); lo=T.sf((v.mean()+.14)/se,N-1); hi=T.sf((.14-v.mean())/se,N-1); h=T.ppf(.975,N-1)*se
    print(f'{n} {v.mean():+.3f} [{v.mean()-h:+.3f},{v.mean()+h:+.3f}] n={N} p={p:.3f} TOST={max(lo,hi):.3f}')
print('--- 研究二主實驗各模型的等價檢定（界線 ±0.14，90% CI）---')
for c in sorted(glob.glob(P+'/study2/runs/s2formal/s2main__*/')):
    R=[]
    for f in sorted(glob.glob(c+'sim*.json')):
        r=json.load(open(f))
        if r.get('dropped'): continue
        for tw,w in r['twins'].items():
            for i,day in enumerate(w['log'],1):
                q=list((day.get('positions') or {}).values())
                if len(q)>=2 and any(p['action']=='sell' for p in q): R+=[(r['sim'],i,int(p['gain']),int(p['action']=='sell')) for p in q]
    q0=pd.DataFrame(R,columns=['file','day','g','sell'])
    for n,q in (('全部',q0),('第2天起',q0[q0.day>1])):
        a=q.groupby(['file','g']).sell.mean().unstack(); v=(a[1]-a[0]).dropna(); N=len(v); se=v.std()/N**.5; h=T.ppf(.95,N-1)*se
        print(f'{os.path.basename(c[:-1]):20}{n} {v.mean():+.4f} 90% CI [{v.mean()-h:+.3f},{v.mean()+h:+.3f}] n={N} TOST={max(T.sf((v.mean()+.14)/se,N-1),T.sf((.14-v.mean())/se,N-1)):.4f}')
