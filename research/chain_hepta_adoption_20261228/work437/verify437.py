"""Replay the published trial selection and a conditional bound on full test windows."""
import base64,hashlib,json,math,zlib
from pathlib import Path
P=Path(__file__).resolve().parent
def check(ok,why):
    if not ok:raise ValueError(why)
def sha(x):return hashlib.sha256(x).hexdigest()
def read(path,expected):
    b=(P/path).read_bytes()
    check(sha(b)==expected,path)
    return json.loads(b)
def captured():
    route=json.loads((P/'route437.json').read_bytes())
    check(route['script_sha256']==sha((P.parent/'work435/control435.py').read_bytes())==
          'a8a801d855aa2dbb0056b32c6941e7b32e12ac4394d329dfec35d3b8f47c793c','script')
    raw=(P/'control435.b64').read_bytes()
    check(len(raw)==21460 and sha(raw)=='dce5cda807cf03b970d650bf5c64b75a40e2fa6915bfcb8c87191e7ab5762491','archive')
    phases=route['phases']
    check([a['command']for a in phases]==['plan','execute','collect','inspect'],'sequence')
    check([a['state']for a in phases]==['PLANNED','REMOTE_TERMINAL','COLLECTED','COLLECTED'],'route')
    check(len(set(a['digest']for a in phases))==1 and all(a['exit']==0 and a['provider']=='colab'for a in phases),'identity')
    check(all(a['success'] and a['artifact']==dict(size=len(raw),sha256=sha(raw))for a in phases[1:]),'receipt')
    x=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
    check(x['phase']=='complete' and x['retrieval']=='official' and len(set(x['chapters']))==12,'phase')
    return x
def score(r):
    seed,w,steps,period=r['spec']
    v=r['validation']
    check([u[0]for u in v]==list(range(0,steps+1,period)) and all(math.isfinite(y) and y>=0 for _,y in v),'validation')
    check(min(v,key=lambda a:(a[1],a[0]))[0]==r['selected'] and r['prefix']!=r['fingerprint'],'step')
    check(r['parameters']==12*w*w+524*w+256,'parameters')
    hist=r['visits']
    check(sum(hist)==104061 and sum(i*n for i,n in enumerate(hist))==512*steps,'visits')
    t=r['test']
    groups,means=t['groups'],t['means']
    check(len(groups)==48 and len(means)==370 and t['n']==23638 and all(math.isfinite(y) and y>=0 for y in means+groups),'test')
    nll=sum(groups)/23638
    check(nll==t['nll'],'reduction')
    residual=[abs(g/512-sum(means[8*i:8*i+8])/8)for i,g in enumerate(groups[:46])]
    residual.extend(abs(g/n-m) for n,g,m in zip((33,53),groups[-2:],means[-2:]))
    check(max(residual)<1e-6,'means')
    q=sorted(means)
    return dict(seed=seed,width=w,steps=steps,parameters=r['parameters'],selected=r['selected'],seconds=r['seconds'],
          unique=sum(hist[1:]),repeated=steps*512-sum(hist[1:]),nll=nll,full=sum(groups[:46])/23552,
          bits=nll/math.log(2),equal_mean=sum(means)/370,entropic=math.log(sum(math.exp(2*y) for y in means)/370)/2,
          p90=q[332]*.9+q[333]*.1,group_mean_residual_max=max(residual))
def lower(h,r,eps=1e-6):
    # If m chunks did not improve, the m smallest lower costs must fit in the total budget.
    # Sum rounding guard makes this conservative. Tail losses are nonnegative.
    upper=(h+eps)*23638+1.e-7
    costs=sorted(64*max(0,y-eps) for y in r['test']['means'][:368])
    m=0
    while m<368 and math.fsum(costs[:m+1])<=upper:m+=1
    return dict(improved_full_min=368-m,mean_advantage_full_min=(math.fsum(costs)-upper)/23552)
def main():
    x=captured()
    p=read('../text_review/pilot401.json','b74afc1e5707fc328634744f1e03326b2677cdda9ddcd4e18ba3398294aaa489')
    h=read('../work423/memory423.json','49becff9d976743eae1087be2d881ec387abe1fd6e64c74bbb8322eb76bd5511')
    check([x['source_bytes'],x['source']]==h['book']==[p['book']['original_bytes'],p['book']['original_sha256']],'source')
    check(h['chapters']==p['chapter_ranges'] and [v[-1]%64 for v in h['chapters'][-2:]]==[34,54],'tails')
    runs=x['runs']
    check([r['spec']for r in runs]==[[2911,32,100,50],[2931,32,400,100],[2931,28,400,100],[2931,29,400,100]],'design')
    check(len(set(r['starts'] for r in runs[1:]))==1 and all(r['visits']==runs[1]['visits'] for r in runs[1:]),'paired GRU')
    stats=list(map(score,runs))
    early=p['arms'][-1]
    check(early['arm']=='gru_mean' and early['seed']==2911 and early['selected_step']==stats[0]['selected'],'calibration')
    cal=abs(early['test']['nll_nats_per_byte']-stats[0]['nll'])
    bigram=abs(x['bigram']-h['bigram'])
    check(cal<=1e-5 and bigram<1e-10,'calibration tolerance')
    vl=[abs(y-d['nll_nats_per_byte']) for (s,y),d in zip(runs[0]['validation'],early['valid']) if s==d['step']]
    check(len(vl)==3,'validation keys')
    rows=[]
    for arm in h['arms']:
        check([arm[k]for k in ('steps','seed','parameters','trained_targets')]==[400,2931,25088,204800],'budget')
        check([v[0]for v in arm['history']]==list(range(0,401,100)) and min(arm['history'],key=lambda v:v[1])[0]==400,'step')
        target=arm['test'][0]
        for s,r in zip(stats[1:],runs[1:]):
            rows.append(dict(profile=arm['name'],width=s['width'],hcsn_nll=target,
                        gru_minus_hcsn=s['nll']-target,gru_minus_hcsn_bits=(s['nll']-target)/math.log(2),
                        gru_minus_hcsn_risk=s['entropic']-arm['test'][5],
                        **lower(target,r)))
    return dict(environment={k:x[k] for k in ['python','torch','numpy','threads']},bigram=x['bigram'],
              calibration=dict(validation_abs=vl,test_abs=cal,bigram_abs=bigram),gru=stats,
              gru_minus_bigram=[s['nll']-x['bigram']for s in stats[1:]],pairs=rows,
              conditional_bound=dict(full_blocks=368,short_lengths=[33,53],epsilon=1e-6))
if __name__=='__main__':print(json.dumps(main(),allow_nan=False,sort_keys=True,indent=2))
