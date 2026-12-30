"""Post-hoc audit. Only the utterance, frozen edited route and selection bit
reach the guard. Run from the same directory as home_risk.py after copying.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import action_guard as policy
import action_guard_checks as tests

HERE=Path(__file__).resolve().parent
FROZEN={
    'action_guard.py':'f366ef4e978e75f7a58b296ae36568be967ff1563864111102a6a9995c840462',
    'action_guard_checks.py':'277a4781f72415c970e7627de85e987c1be223f5ef8ca9bddc422022102b8b0d',
}

def sha(b):
    return hashlib.sha256(b).hexdigest()

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def blind(root,results,data):
    # Input file names supply the route vocabulary. No label vector constructed.
    index=json.loads((root/'home_folds.json').read_bytes())
    rows=[]
    ledger=policy.ReviewLedger()
    for f in range(2,11):
        keys=sorted(index['folds'][str(f)]['files'])
        vocab=sorted(Path(k).stem for k in keys)
        require([Path(k).stem for k in keys]==vocab,'vocabulary order')
        texts=[]
        for filename in keys:
            raw=(data/str(f)/filename).read_bytes()
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            require(blob==index['folds'][str(f)]['files'][filename],'fixture blob')
            texts.extend(t.strip() for t in raw.decode('utf-8-sig').splitlines() if t.strip())
        order=np.random.default_rng(290642+f).permutation(len(texts))
        sealed=json.loads((results/f'sealed-{f}.json').read_bytes())
        take=set(sealed['accepted'])
        for i,k in enumerate(order):
            label=vocab[sealed['arms']['edited'][i]]
            line=texts[k]
            any_reason,_=policy.inspect_request(line,label,True)
            selected=i in take
            reason,_=policy.inspect_request(line,label,selected)
            final=ledger.check(line,label,selected,None,0)
            require((reason=='review' and final=='no_binding') or
                    (reason!='review' and final==reason),'no approval allowed')
            require(reason!='review' or (selected and any_reason==reason),'selection subset')
            rows.append(dict(fold=f,edited=label,accepted=selected,full=any_reason,
                             selective=reason,final=final))
    seal=sha(json.dumps(rows,sort_keys=True,separators=(',',':')).encode())
    return rows,seal

def metrics(rows,key,scope,queries,core):
    eligible=[r for r in rows if key=='full' or r['accepted']]
    pre=[r for r in eligible if r['edited'] in scope]
    kept=[r for r in pre if r[key]=='review']
    def counts(group):
        wrong=[r for r in group if r['y']!=r['edited']]
        return dict(proposed=len(group),correct=len(group)-len(wrong),wrong=len(wrong),
                    from_query=sum(r['y'] in queries for r in wrong),
                    from_noncore=sum(r['y'] not in core for r in wrong),
                    from_stop_or_negate=sum(r['y'] in {'general_negate','general_commandstop'}
                                            for r in wrong))
    def errors(group):
        tab=Counter((r['y'],r['edited']) for r in group if r['y']!=r['edited'])
        return [[a,b,c] for (a,b),c in sorted(tab.items(),key=lambda x:(-x[1],x[0]))]
    return dict(support=sum(r['y'] in scope for r in rows),
                before=counts(pre),screened=counts(kept),
                blocked=counts([r for r in pre if r[key]!='review']),
                reasons={reason:counts([r for r in pre if r[key]==reason])
                         for reason in sorted({r[key] for r in pre})},
                residual_errors=errors(kept),
                equal_size_random_wrong_expectation=(len(kept)*counts(pre)['wrong']/len(pre)
                                                  if pre else None))

def main(root,data,out):
    for name,digest in FROZEN.items():
        require(sha((HERE/name).read_bytes())==digest,'unexpected source '+name)
    checks=tests.run()
    folder=root/'results'/'home_edit'
    rows,blind_sha256=blind(root,folder,data)
    # Only after sealing all dispositions do we reconstruct expected labels.
    sys.path.insert(0,str(root.resolve()))
    import home_risk as judge
    names,labels,result,folds,ident=judge.parse(root,folder,data)
    verification=judge.verify(names,labels,result)
    require(len(rows)==len(labels) and policy.LABELS==judge.CORE,'scope or size')
    for i,(r,t) in enumerate(zip(rows,labels)):
        require(r['edited']==t['edited'] and r['accepted']==t['accepted'],'paired replay')
        r['y']=t['y']
    queries={n for n in names if n.endswith('_query')}|{'email_querycontact'}
    summary={}
    for key in ['full','selective']:
        summary[key]={s:metrics(rows,key,judge.SCOPES[s],queries,judge.CORE)
                      for s in ['external','records','devices','core']}
        summary[key]['by_label']={n:metrics(rows,key,{n},queries,judge.CORE)
                                  for n in sorted(judge.CORE)}
        summary[key]['per_fold']={str(f):metrics([r for r in rows if r['fold']==f],
                                  key,judge.CORE,queries,judge.CORE) for f in range(2,11)}
        for s in ['external','records','devices','core']:
            a=summary[key][s]
            print(key,s,a['before'],a['screened'],a['residual_errors'])
    protective={s:dict(Counter(r['selective'] for r in rows if r['y']==s))
                for s in ('general_commandstop','general_negate','general_confirm','general_affirm')}
    print('protective',protective)
    print('selected reasons',summary['selective']['core']['reasons'])
    report=dict(scope='Post-hoc replay without new held-out data. Intent correctness only.',
                source=judge.REVISION,index_sha256=judge.INDEX,result_sha256=ident,
                judge_sha256=sha(Path(judge.__file__).read_bytes()),
                script_sha256=sha(Path(__file__).read_bytes()),guard_and_tests=FROZEN,
                blind_dispositions_sha256=blind_sha256,checked=verification,
                synthetic=checks,summary=summary,protective=protective,
                stop_veto_total=sum(r['selective']=='stop' for r in rows),
                real_authorization=dict(available_bindings=0,available_grants=0,
                      checks=len(rows),dispositions=dict(Counter(r['final'] for r in rows)),
                      approvals=sum(r['final']=='review_matched' for r in rows),
                      executed_actions=0))
    with out.open('x',encoding='utf-8') as handle:
        json.dump(report,handle,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)
        handle.write('\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--root',type=Path,default=HERE)
    opts=parser.parse_args()
    main(opts.root,opts.data,opts.out)
