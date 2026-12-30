"""Independent verification of the fourth sealed panel and its paired tests.
Binary block tails use coefficients in a carry-free integer generating polynomial.
This script emits no question, topic, candidate, label, index or raw prediction.
"""
from pathlib import Path
import os,sys,re,math,json,hashlib
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import product
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for key in ('METAPILOT_HOME','META_THIRD_HOME'):
    if key in os.environ:sys.path.insert(0,os.environ[key])
import observer_audit as earlier
import fourth_source_check as check
import fourth_sample as panel
from observer_audit import sha,pin,need,graph,classes,identity,compare_sets,archive
PRIMARY='fa01e14e3a19425668fda2d53895113138e9fe0cac2c0c1269016bdd572c33bf'
RECEIPT='e3f020ed6f8a82ba6748ea1955dd5ea1e0cb1cbb9809a36db02de2f108af9534'
BLOCK='dff3686d0c0402bd1d66a795d09cb194a270183804fbeb3bcb935ecf7a670ccb'
CHECK='b024b404f870cb4ce51c8952274ae2f2cf7b3d5412414fd8fa42e005d304f5eb'
def polynomial(row):
    d=[abs(a)for a in row if a]
    bits=len(d)+1
    x=1
    for n in d:x+=x<<(bits*n)
    u=sum(row);size=sum(d)
    one=two=total=0
    for i in range(size+1):
        coefficient=(x>>(bits*i))&((1<<bits)-1)
        signed=-size+2*i
        total+=coefficient
        if signed>=u:one+=coefficient
        if abs(signed)>=abs(u):two+=coefficient
    need(total==2**len(d))
    return [one,two,total]
@lru_cache(maxsize=1)
def sample():
    return tuple(int.from_bytes(hashlib.sha256(b'MetaQA-panel4-sign-check-v1\x00'+i.to_bytes(4,'big')).digest()[:6],
                                byteorder='little')for i in range(32767))
def rational(row):
    denominator=math.lcm(*(x.denominator for x in row))
    vals=[int(v*denominator)for v in row]
    actual=sum(vals)
    nonzero=[i for i,x in enumerate(vals)if x]
    if len(nonzero)<=16:
        one=two=0;n=2**len(nonzero)
        for mask in range(n):
            t=actual-2*sum(vals[i]for b,i in enumerate(nonzero)if mask&(1<<b))
            one+=t>=actual;two+=abs(t)>=abs(actual)
        return [one,two,n]
    one=two=1
    for mask in sample():
        t=actual-2*sum(vals[i]for i in nonzero if mask&(1<<i))
        one+=t>=actual;two+=abs(t)>=abs(actual)
    return [one,two,32768]
def validate_permutations(expected,candidate,reference,index,blocks):
    counter=0
    for group,metrics in expected.items():
        ids=index[group]
        if not ids:need(metrics is None);continue
        for k,r in metrics.items():
            row=[0]*48
            for i in ids:
                if k=='f1':delta=candidate[1][i]-reference[1][i]
                else:delta=int(i in candidate[0][k])-int(i in reference[0][k])
                row[blocks[i]]+=delta
            count=rational(row)if k=='f1'else polynomial(row)
            need(count==r['counts']and len(ids)==r['n'])
            need(r['better']==sum(x>0 for x in row)and r['worse']==sum(x<0 for x in row))
            need(r['active']==r['better']+r['worse'])
            need(float(sum(row)/len(ids))==r['delta'])
            need(r['positive_p']==count[0]/count[2] and r['two_sided_p']==count[1]/count[2])
            counter+=1
    return counter
def inputs(folder,seal,program,test):
    obj=json.loads(pin(folder/'seal.json',seal))
    need(obj['program']==program and obj['test']==test)
    result={}
    for name,records in obj['files'].items():
        need(re.fullmatch('[a-z0-9]+',name))
        r={}
        for f,v in records.items():
            need(Path(v['name']).name==v['name'])
            r[f]=[json.loads(x)for x in pin(folder/v['name'],v['sha256']).splitlines()]
            need(len(r[f])==768)
        need(set(r)=={'subjects','top10','relations','answers'})
        for key,top,route,answers in zip(r['subjects'],r['top10'],r['relations'],r['answers'],strict=True):
            need(type(key)is int and type(top)is list and len(set(top))==len(top)<=10)
            need(key==(top[0]if top else -1)and all(type(i)is int and 0<=i<43234 for i in top))
            need(type(route)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',route))
            need(type(answers)is list and len(set(answers))==len(answers)and all(type(x)is str and x for x in answers))
        result[name]=r
    return result
def evidence(source,pinfile,meta,previous,third,training,owner,public,manual,proj):
    pin(Path(check.__file__),CHECK)
    need(check.verify(meta,previous,third,owner,public)['rechecked_length_and_crc']==768)
    rec,order,blocks,_=panel.table(meta,previous,third,owner)
    need(check.commitment(order)==proj['order_commitment'] and check.commitment(blocks)==proj['block_commitment'])
    past,xt,oldx=earlier.reproduce(meta,previous,third/'owner',third/'third_blind')
    oldx.update(xt)
    nums=archive(public/'test.npz',proj['projection'],768)
    tr={a for a,_,_ in archive(training/'train.npz',earlier.TRAIN,598)}
    qs=[json.loads(v)for v in pin(training/'train_questions.jsonl',earlier.TEXT).splitlines()]
    old={identity(q)[1]for q in qs[:288]};forms=sorted({identity(q)[1]for q in qs})
    topics={identity(q)[0]for q in qs}
    route_list=[k for row in pin(manual,earlier.ROUTES).decode().splitlines()for k in row.split()[1:]]
    lookup=dict(zip(forms,route_list,strict=True));traces={lookup[t]for t in old}
    catalog={int(k):v for k,v in (l.split('\t')for l in pin(previous/'entity/kb_entity_dict.txt',earlier.DICTIONARY).decode().splitlines())}
    need(len(catalog)==43234)
    cfg=json.loads(pin(pinfile,earlier.PINS))
    def data(name):
        n,h=cfg[name];b=pin(source/name,h);need(len(b)==n)
        return b.decode('utf8').splitlines()
    db=graph(data('kb.txt'))
    bank={h:data(f'{h}-hop/vanilla/qa_test.txt')for h in (1,2,3)}
    official={h:classes(source,cfg,'test',h)for h in (1,2,3)}
    prior={bank[h][i].partition('\t')[0]for panels in past for h,i in panels}
    train=set(qs)
    g=defaultdict(set);seen_x=set();seen_q=set()
    truth=[]
    for i,(h,j)in enumerate(order):
        q,ans=bank[h][j].split('\t')
        s,t=identity(q);p=official[h][j]
        truth.append((s,p,set(ans.split('|'))))
        g['all'].add(i);g[f'{h}-hop'].add(i)
        g['seen_topic'if s in topics else 'novel_topic'].add(i)
        g['old'if t in old else 'additional'if t in lookup else 'unseen'].add(i)
        g['route_old'if p in traces else 'route_additional'if p in route_list else 'route_uncovered'].add(i)
        x=nums[i][0]
        if q not in prior and x not in oldx:g['not_prior'].add(i)
        if q not in train and x not in tr:g['not_train'].add(i)
        if q not in prior|train:g['without_text_overlap'].add(i)
        if x not in tr|oldx:g['without_mfcc_overlap'].add(i)
        if q not in prior|train and x not in tr|oldx:
            g['not_prior_or_train'].add(i)
            if x not in seen_x and q not in seen_q:g['deduplicated'].add(i)
        seen_x.add(x);seen_q.add(q)
    return db,catalog,truth,g,blocks
def verify(source,pins,meta,previous,third,train,owner,public,manual,folder,scores,seal,program,digest):
    proj=json.loads(pin(owner/'receipt_fourth.json',RECEIPT))
    score=json.loads(pin(scores,digest))
    need(score['score']==PRIMARY and score['block_implementation']==BLOCK and score['seal']==seal and score['program']==program)
    all_arms=inputs(folder,seal,program,proj['projection'])
    need(set(all_arms)==set(score['arms']))
    db,cat,truth,groups,blocks=evidence(source,pins,meta,previous,third,train,owner,public,manual,proj)
    matrices={name:compare_sets(obj,cat,db,truth)for name,obj in all_arms.items()}
    n=0
    for name,values in matrices.items():
        for row in score['arms'][name].values():
            if row:
                z=row['route_summary']
                z['emitted_types']=z.pop('predicted_types')
        n+=earlier.check_groups(score['arms'][name],values,truth,groups)
    checked=permutations=0
    need(score['comparisons'].keys()==score['checks'].keys())
    for pair,results in score['comparisons'].items():
        candidate,base=pair.split('_vs_')
        a,b=matrices[candidate],matrices[base]
        checked+=earlier.check_pair(results,a,b,groups)
        permutations+=validate_permutations(score['checks'][pair],a,b,groups,blocks)
    return dict(seal=seal,program=program,evaluation=digest,arm_count=len(matrices),nonempty_arm_groups=n,
            comparisons=len(score['comparisons']),nonempty_pair_groups=checked,
            verified_tails=permutations,n=768,blocks=48,source=sha(Path(__file__).read_bytes()))
def controls():
    import fourth_blocks
    pin(Path(fourth_blocks.__file__),BLOCK)
    tests=0
    for n in range(1,49):
        for v in ([0]*n,[i%17 for i in range(n)],[(-1)**i*(i%17)for i in range(n)],[-16]*n):
            row=v+[0]*(48-n)
            need(polynomial(row)==fourth_blocks.tail(row,768)['counts'])
            tests+=1
    for n in (0,1,7,16,17,23,48):
        row=[Fraction((-1)**i,i+2)for i in range(n)]+[0]*(48-n)
        need(rational(row)==fourth_blocks.tail(row,768,True)['counts'])
        tests+=1
    return dict(synthetic_only=True,differential_controls=tests,source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:v=controls()
    else:
        need(len(sys.argv)==15)
        v=verify(*map(Path,sys.argv[1:12]),*sys.argv[12:])
    print(json.dumps(v,sort_keys=True,indent=2))
