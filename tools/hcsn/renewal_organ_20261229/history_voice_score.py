"""Evaluate locked, unlabeled predictions after checking the frozen input and script."""
import json,sys,hashlib
from pathlib import Path
def need(x):
    if not x:raise ValueError('invalid artifact')
def sha(b):return hashlib.sha256(b).hexdigest()
def score(y,z):
    c=[[0]*10 for j in range(10)]
    for a,b in zip(y,z):c[a][b]+=1
    need(all(sum(t)>0 for t in c))
    return {'right':sum(c[j][j]for j in range(10)),'macro_recall':sum(t[j]/sum(t)for j,t in enumerate(c))/10,'confusion':c}
def compare(y,x,z):
    gain=harm=change=0
    for a,b,c in zip(y,x,z):
        gain+=a!=b and c==a;harm+=a==b and c!=a;change+=b!=c
    return {'improve':gain,'hurt':harm,'changed':change}
def main(prefix,pred,out):
    p=Path(pred);m=json.loads(Path(prefix+'.json').read_text())
    x=Path(prefix+'.f32').read_bytes()
    seal=json.loads((p/'sealed.json').read_bytes())
    need(seal['inference']=='27392b611909eb2b6e7bc353e25d2ca728a36bbca507363e382f05d510ac4479')
    need(sha(Path(__file__).with_name('history_voice_infer.py').read_bytes())==seal['inference'])
    need(seal['source']==sha(x)==m['x']=='924c1a82be310ee4bcb47ad61614b0e764b9b288ffa51da0fead43a8cec5e60c')
    n=seal['n'];need(len(x)==n*384 and n==m['n']==4620)
    tags=['bag','ordered','reverse','ema','phase','silent','joint','joint_silent','joint_ema']
    z={}
    for k in tags:
        v=(p/(k+'.u8')).read_bytes()
        need(len(v)==n and max(v)<10 and sha(v)==seal['predictions'][k])
        z[k]=v
    y=Path(prefix+'.u8').read_bytes()
    need(len(y)==n and max(y)<10 and sha(y)==m['y']=='73a0cf2f7f24cb81ff0391d27de793e7e115e8e1b825dcf207d9357c25588ea2')
    stats={};seen=set()
    for name,t in m['panels'].items():
        b=t['offset'];e=b+t['n'];a=y[b:e];f=x[b*384:e*384]
        need(sha(a)==t['y'] and sha(f)==t['x'])
        distinct={f[i:i+384]for i in range(0,len(f),384)}
        scores={k:score(a,v[b:e])for k,v in z.items()}
        pairs=[('ordered','joint'),('joint_silent','joint'),('joint_ema','joint'),('silent','phase'),('bag','ordered'),('reverse','ordered')]
        edits={u+'_to_'+w:compare(a,z[u][b:e],z[w][b:e])for u,w in pairs}
        stats[name]={'n':len(a),'duplicates_within':len(a)-len(distinct),'duplicates_previous':len(distinct&seen),
            'majority_count':max(a.count(i)for i in range(10)),'scores':scores,'transitions':edits}
        seen.update(distinct)
    with Path(out).open('x')as report:
        json.dump({'seal':seal,'panels':stats},report,separators=(',',':'));report.write('\n')
    for name,m in stats.items():print(name,m['n'],[v['right']for v in m['scores'].values()],m['duplicates_previous'])
if __name__=='__main__':main(*sys.argv[1:])
