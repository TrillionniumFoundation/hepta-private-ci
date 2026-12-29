"""Verify Colab and local records using integer intervals and independent byte accounting."""
from pathlib import Path
from itertools import product
import argparse, hashlib, json, struct, runpy
D=Path(__file__).resolve().parent
def need(ok,s):
    if not ok:raise ValueError(s)
def sha(b):return hashlib.sha256(b).hexdigest()
def load(n):return json.loads((D/n).read_bytes())
def winner(logit):return max(range(len(logit)),key=lambda k:(logit[k],-k))
def certify(x,vs,q):
    # An affine form gains at least x_i * floor(v_i/q) * q + min(x_i,0)*(q-1).
    zl=(q-1)*sum(n for n in x if n<0)
    zu=(q-1)*sum(n for n in x if n>0)
    intervals=[(0,0)]
    for v in vs:
        a=sum(xi*(wi//q)for xi,wi in zip(x,v))*q
        intervals.append((a+zl,a+zu))
    # Lexicographic endpoint comparison includes the class index for ties.
    sure=[a for a in range(3)if all(a==b or (intervals[a][0],-a)>(intervals[b][1],-b)for b in range(3))]
    need(len(sure)<=1,'one maximum')
    return sure[0]if sure else 255
def boundaries(code):
    checks=0
    for v,w in product([-65535,-32768,-1,0,1,32767,65535],repeat=2):
        values=[v]+[0]*256+[w]+[0]*256
        data=code['encode'](values)
        need(code['lower'](data)==(values,0),'lossless')
        for k in sorted({1,data[0],(data[0]+1)//2}):
            prefix=code['lower'](data[:1+65*k])
            for t in (-8,0,8):
                x=[t]+[0]*256
                pick=code['partial'](prefix,x)
                need(pick is None or pick==winner([0,t*v,t*w]),'tie or sign')
                need((255 if pick is None else pick)==certify(x,[values[:257],values[257:]],2**(data[0]-k)),'boundary')
                checks+=1
    return checks
def verify():
    code=runpy.run_path(str(D/'planes103.py'))
    plain=load('stream98.json')
    groups=load('collected102.json')
    local=load('planes103.json')
    planes=load('collected103.json')
    for name,h in [('collected102.json','388ea4053118d8a27983404f8edca31d454226bee56d6fdf3e3bfb5fd9dff109'),('collected103.json','b5910c3562c3d79e4b223845babeb5657ad9f95d0c5b51cdce3f91c23d639767')]:
        need(sha((D/name).read_bytes())==h,'collected '+name)
    need((D/'groups102.json').read_bytes()==(D/'collected102.json').read_bytes(),'full byte comparison')
    engines=[local.pop('compression'),planes.pop('compression')]
    need(engines==['1.4','1.3'] and local==planes,'record comparison')
    for obj in [plain,groups,planes]:
        need(obj['production'] is False and obj['labels'] is False and obj['training'] is False and obj['historical'] is True,'scope')
        need(obj['rows']==271 and len(obj['models'])==3 and obj['input_digest']==sha(code['raw']),'inputs')
    raw=code['raw']
    checks=boundaries(code)
    cases=code['inputs']()
    result=[]
    for i,w in enumerate((raw[:1542],raw[1542:3084],code['load']())):
        c=planes['models'][i];b=groups['models'][i];a=plain['models'][i]
        need(sha(w)==a['weight']==b['model']==c['matrix'],'version')
        need([s['settled'] for s in a['masks']]==[0]*15+[271],'byte slices')
        grouped=[]
        for r in b['experiment']:
            orders=r['orders']
            need(len({tuple(e['order']) for e in orders})==len(orders)==24,'distinct permutations')
            for e in orders:
                need(e['cold']==e['fetched']+271*r['index_bytes'],'metadata charged')
            grouped.append([r['group'],r['index_bytes'],max(e['settled'][3]for e in orders),sum(e['cold']for e in orders)])
        weights=struct.unpack('<771h',w)
        cols=[weights[j::3] if i else weights[257*j:257*(j+1)]for j in range(3)]
        diff=[tuple(y-x for x,y in zip(cols[0],co))for co in cols[1:]]
        truth=bytes(winner([sum(u*v for u,v in zip(x,co))for co in cols])for x in cases)
        need(sha(truth)==c['ref']['choice']==b['full']['choice']==a['choice'],'reference decision')
        width=min(j for j in range(1,18) if all(-2**(j-1)<=w<2**(j-1)for col in diff for w in col))
        need(width==c['width']==len(c['stages']) and c['tight']==1+(514*width+7)//8,'width')
        for k,st in enumerate(c['stages'],1):
            obs=bytes(certify(x,diff,1<<(width-k))for x in cases)
            need(all(y==255 or y==t for y,t in zip(obs,truth)),'all decisions')
            need(sha(obs)==st['outcomes'] and k==st['k'],'prefix choice')
            n=obs.count(255)
            need(st['settled']==271-n and n==st['additional_rounds'],'coverage')
            need(271+65*(271*k+n*(width-k))==st['bytes_two_round'],'cost')
        s=c['stages'][6]
        result.append(dict(matrix=sha(w),width=width,grouped=grouped,tight=c['tight'],all_planes=c['bytes_full'],
                prefix=s['head'],certain=s['settled'],supplement=s['additional_rounds'],payload=s['bytes_two_round'],
                seven_bit_savings_numerator=271*c['tight']-s['bytes_two_round'],max_surcharge_if_positive=(271*c['tight']-s['bytes_two_round']-1)//s['additional_rounds']))
    return dict(engines=engines,observations=271,independent_holdouts=0,production=False,sign_and_tie_cases=checks,
                historical_queries=len(cases)*len(result),prefix_checks=271*sum(x['width']for x in result),models=result)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true')
    raw=(json.dumps(verify(),indent=2,sort_keys=True)+'\n').encode()
    if p.parse_args().check:
        need((D/'verified.json').read_bytes()==raw,'verification differs')
        print('PASS',sha(raw))
    else:print(raw.decode(),end='')
