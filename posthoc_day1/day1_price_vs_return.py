# 事後檢查（未事先登記）：研究二 Haiku 價格版 − 報酬率版，同編號模擬配對；全部天數 vs 排除第 1 天的計數。
import json,glob,os,sys,numpy as np
from scipy.stats import t as T
P=sys.argv[1]+'/study2/runs/s2formal/'
def des(cell,first,last=99):
    o={}; meta={}
    for f in sorted(glob.glob(P+cell+'/sim*.json')):
        r=json.load(open(f)); n={0:[0,0],1:[0,0]}
        if r.get('dropped'): continue
        for tw in r['twins'].values():
            for i,day in enumerate(tw['log'],1):
                ps=(day.get('positions') or {}).values()
                if not first<=i<=last or len(ps)<2 or not any(p['action']=='sell' for p in ps): continue
                for p in ps: n[int(p['gain'])][0]+=p['action']=='sell'; n[int(p['gain'])][1]+=1
        meta[r['sim']]=(r['coins'],r.get('window'),r.get('persona'))
        if n[0][1] and n[1][1]: o[r['sim']]=n[1][0]/n[1][1]-n[0][0]/n[0][1]
    return o,meta
def ci(v):
    v=np.array(v); n=len(v); se=v.std(ddof=1)/n**.5; h=T.ppf(.975,n-1)*se; m=v.mean()
    return f'{m:+.3f} [{m-h:+.3f},{m+h:+.3f}] n={n} t檢定p={2*T.sf(abs(m/se),n-1):.5f}'
for name,q in (('全部',(1,99)),('只計第1天',(1,1)),('排除第1天',(2,99))):
    a,ma=des('s2price__haiku',*q); b,mb=des('s2main__haiku',*q); k=sorted(set(a)&set(b))
    assert all(ma[i]==mb[i] for i in set(ma)&set(mb)),'硬幣／視窗／客群未配對'
    print(name,'| 價格版',ci(list(a.values())),'| 報酬率版',ci(list(b.values())),'| 配對差',ci([a[i]-b[i] for i in k]))
