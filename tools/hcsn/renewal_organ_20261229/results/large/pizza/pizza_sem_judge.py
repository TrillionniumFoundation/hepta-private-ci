"""Open synthetic targets after locked forecasts, recompute all votes from the independent side."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,sys,json
VALUES={'COUNT':1,'SIZE':2,'TOPPING':4,'STYLE':5,'AMOUNT':6,'DRINK':7,'PACK':8,'VOLUME':9,'OMIT':10}
PLAN='586cc243d3c331a533008e4dafe97785edbd4171ca460881f7c5e82e6445b80f'
INPUT='71754f3a115000d4538c3f3d919190ef4d2b23edfc04dbcdec87572d378770a5'
SEAL='930d3d01ffbc789d0dd9e3c7c438ddb4fccd341ca29dfd81a02c59da53feda98'
FIT='d3e4d4c4284bac5db32bcb9e9451a5ebde3299974b79faf1a5890f6a9046ba25'
def require(ok):
    if not ok:raise ValueError('aggregate verification')
def data(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(p,pin):
    raw=p.read_bytes()
    require(sha(raw)==pin)
    return json.loads(raw)

def performance(ids,v,raw,target):
    n=len(ids)
    correct=sum(v[i]==target[i]for i in ids)
    bad=sum(v[i]!=0 and v[i]!=target[i]for i in ids)
    return [n,correct,bad,n-correct-bad,sum(v[i]==0 and raw[i]==target[i]for i in ids),
            sum(v[i]==0 and raw[i]!=0 and raw[i]!=target[i]for i in ids)]
def bind(d):
    source=read(d/'pizza_sem_input.json',INPUT)
    pin=read(d/'pizza_sem_seal.json',SEAL)
    require(pin['inputs']==INPUT and pin['plan']==PLAN and pin['fit']==FIT)
    data0=read(d/'output/forecast.json',pin['forecasts'])
    messages=read(d/'blind/utterance.json',source['messages'])
    origins=read(d/'blind/origin.json',source['source'])
    rows=read(d/'private/oracle.json',source['reference'])
    require(messages==[x[0]for x in rows]and origins==[x[1]for x in rows])
    require(all(x[0]['focus'].upper()==x[2][1]for x in rows))
    require(len(rows)==pin['rows']==1072)
    require(sum(len(x['focus'])>8 for x in messages)==pin['invalid_input'])
    return rows,data0,pin

def score(d):
    rows,obs,pin=bind(d)
    truth=[VALUES[x[2][0]]for x in rows];n=len(rows)
    groups=defaultdict(list);syn=defaultdict(list);twin=defaultdict(list)
    for i,(source,zone,role,sector,kind,cluster)in enumerate(rows):
        for name in (sector,sector+'_'+zone,'all'):
            groups[name].append(i)
        if sector=='paraphrase':
            syn[tuple(cluster)].append(i)
            groups['p_'+kind].append(i)
            if len(source['focus'])>8:groups['bad_format'].append(i)
        elif sector=='twin':twin[tuple(cluster)].append(i)
    require(len(syn)==180 and all(len(x)==4 and len({truth[i]for i in x})==1 for x in syn.values()))
    require(len(twin)==160)
    for a,b in twin.values():
        require(rows[a][0]==rows[b][0]and rows[a][1]!=rows[b][1]and truth[a]!=truth[b])
    bank=obs['bank']
    for i,v in enumerate(bank):
        possible=sorted({z[i] for k,z in obs['proposals'].items() if k not in ('parent','undo')and z[i]})
        require(v==possible)
    result={}
    for arm,methods in obs['results'].items():
        family={}
        for name,pred in methods.items():
            old=obs['proposals'][arm]if arm!='bank'else [0]*n
            allowed=obs['witness'][name]
            require(len(pred)==n)
            if arm=='bank':replay=[w if w in v else 0 for v,w in zip(bank,allowed)]
            elif name=='raw':replay=old
            else:replay=[k if k==w else 0 for k,w in zip(old,allowed)]
            require(replay==pred)
            if name in ('fixed','A_only','both','MIX','raw','missing'):
                require(all(pred[i]==pred[j]for i,j in twin.values()))
            subsets={k:performance(v,pred,old,truth)for k,v in groups.items()if k in ('all','twin','broken','paraphrase','paraphrase_A','paraphrase_B','twin_A','twin_B')or name in ('raw','robust')}
            summary=Counter()
            for ids in syn.values():
                guess={pred[i]for i in ids}
                summary['uniform']+=int(len(guess)==1)
                summary['uniform_blank']+=int(guess=={0})
                summary['all_right']+=int(guess=={truth[ids[0]]})
            for i,j in twin.values():
                count=int(pred[i]==truth[i])+int(pred[j]==truth[j])
                summary['pair_'+str(count)]+=1
                summary['same_active']+=int(pred[i]==pred[j]and pred[i]!=0)
            family[name]=dict(by=subsets,blocks=dict(summary))
        result[arm]=family
    aux={}
    for name,v in obs['witness'].items():
        if name=='raw':continue
        aux[name]={k:performance(ids,v,[0]*n,truth)[:4]for k,ids in groups.items()if k in ('twin','paraphrase','broken')}
    upper={layer:[len(ids),sum(truth[i]in bank[i]for i in ids),sum(bool(bank[i])for i in ids)]for layer,ids in groups.items()if layer in ('twin','paraphrase','broken','all')}
    both=sum(truth[i]in bank[i]and truth[j]in bank[j]for i,j in twin.values())
    # Error and abstention terms in the identity risk lower bound.
    for m in ('fixed','A_only','both','MIX','missing'):
        for k in result:
            n0,h,b,r,_,_=result[k][m]['by']['twin']
            require(n0==320 and b>=h and h<=160)
    return dict(sha=sha(Path(__file__).read_bytes()),sealed=SEAL,invalid=pin['invalid_input'],
        columns=['n','exact','wrong_pass','empty','correct_block','wrong_block'],
        arms=result,aux=aux,bank_limits=upper,both_in_bank=both,old_equals_undo=(result['parent']==result['undo']))
if __name__=='__main__':
    d=Path(sys.argv[1]);obj=score(d)
    raw=data(obj)
    with (d/'pizza_sem_result.json').open('xb')as f:f.write(raw)
    print(sha(raw),obj['invalid'],obj['bank_limits'],obj['both_in_bank'])
    for k,r in obj['arms'].items():
        for method,q in r.items():
            if method in ('raw','robust','fixed','A_only','swapped','MIX','nearest'):
                print(k,method,q['by']['paraphrase'],q['by']['twin'],q['by']['broken'],q['blocks']['all_right'],q['blocks'].get('pair_2',0))
