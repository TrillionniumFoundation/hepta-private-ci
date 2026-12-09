"""Exact accounting and independent complete-route scores; does not import a search kernel."""
from fractions import Fraction
import gzip,hashlib,json,math,sys
from pathlib import Path

D=Path(__file__).resolve().parent
source=(D.parent/'metric-science.json.gz').read_bytes()
assert hashlib.sha256(source).hexdigest()=='93aacfa7c1ce2d17ed30d8695d098f21644fe9dd51143d38fb45e629725c5482'
b=(D/'shadow-result.json').read_bytes();assert hashlib.sha256(b).hexdigest()=='df54a67cc23fd759e3c7c16180382cd1a1e04bfcb16df1e3ac999b576ae7bf21'
packet=json.loads(gzip.decompress(source));z=json.loads(b)
assert z['ok'] and len(z['measured'])==2 and len(z['cases'])==24
lookup={(2,256):(11776,2),(35,1024):(10240,1)};end={}
for entry in z['measured']:
    i,w=entry['i'],entry['width'];c,first=lookup[i,w]
    assert entry['calls']==7 and entry['counts'][0]==c and entry['events'][0][3]=='reused'
    assert all(x[4]==0 for x in entry['events'])
    r=packet['rows'][i];n=r['n'];d=[[0 if a==b else 10**12 for b in range(n)] for a in range(n)]
    for a,b,v in r['edges']:d[a][b]=d[b][a]=v
    for k in range(n):
        for a in range(n):
            ak=d[a][k];dk=d[k];da=d[a]
            for b in range(n):da[b]=min(da[b],ak+dk[b])
    e=entry['endpoint']
    for k,v in [('cur','current'),('best','value')]:
        t=list(bytes.fromhex(e[k]));assert sorted(t)==list(range(n)) and sum(d[a][b] for a,b in zip(t,t[1:]+t[:1]))==e[v]
    end[i,w]=e['value']
total=[Fraction(0) for _ in range(4)];reused=0
for row in z['cases']:
    i,l0,n,n0,w,w0,*tail=row;r=packet['rows'][i]
    assert r['family']=='chorded' and r['L0']==l0
    for j,a,observed,shadow in [(256,3,n,n0),(1024,4,w,w0)]:
        measured=r['live'][a];assert observed==measured['L']
        adopted=sum(x[3] for x in measured['events'])
        if adopted:assert adopted==1 and end[i,j]==shadow
        else:assert observed==shadow;reused+=1
    direct=w-n;terms=[w-w0,w0-n0,n0-n];assert direct==sum(terms) and tail==[direct,*terms]
    total=[s+Fraction(v,l0) for s,v in zip(total,tail)]
assert reused==46 and z['calls']==14 and z['counts']==[sum(m['counts'][j] for m in z['measured']) for j in range(6)]
assert z['counts'][0]==22016
assert all(v/24==Fraction(r['numerator'],r['denominator']) for v,r in zip(total,z['means']))
print(json.dumps({'reviewed_means':[str(v/24) for v in total],'new_kernel_calls':0,'reconstructed_endpoint_tours':4,'reused_endpoints':reused,'new_campaigns':0},sort_keys=True))
