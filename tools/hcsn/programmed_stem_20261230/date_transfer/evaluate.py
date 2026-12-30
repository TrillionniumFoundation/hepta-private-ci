"""Strict local position plus two dates evaluator, after both predictions."""
from spec import *
from collections import defaultdict
def datevalue(r):
    if isinstance(r,dict):
        r=next((v for k,v in r.items() if k.lower()=='date'),None)
    if isinstance(r,str) and re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}',r):return r
    return None
def answer(obj):
    v=obj.get('Value') or {}
    if not isinstance(v,dict):v={}
    return [obj.get('Start'),obj.get('Length'),datevalue(v.get('PastResolution')),datevalue(v.get('FutureResolution'))]
def measure(folder,pred):
    z=json.loads(pred.read_bytes())
    guard(profile()==z['profile'] and sha(enc(z['output']))==z['decisions'])
    report={}
    for lang in sorted(SRC['files']):
        batches=defaultdict(lambda:{k:Counter() for k in HEADS})
        pairs={k:Counter() for k in HEADS}
        seen=set()
        diag=Counter()
        for s,row in zip(raw(lang,folder),z['output'][lang],strict=True):
            ref=(s.get('Context') or {}).get('ReferenceDateTime')
            text=s['Input']
            key=text,ref
            target=[answer(t) for t in s.get('Results',[])]
            pos=all(all(type(v)==int for v in t[:2]) for t in target)
            valid=pos and all(t[2] and t[3] for t in target) and 'Results' in s and not s.get('IgnoreResolution',False)
            unknown=getref(ref)==None
            diff=valid and any(t[2]!=t[3] for t in target)
            diag.update(n=1,unique=int(key not in seen),missing_position=int(not pos),invalid=int(not valid),empty=int(not target),
                        reference_missing=int(unknown),ignore=int(bool(s.get('IgnoreResolution'))),ambiguous=int(diff),
                        platform_flag=int(bool(s.get('NotSupported') or s.get('NotSupportedByDesign'))))
            scopes=['all','unanchored' if unknown else 'anchored']
            if key not in seen:scopes.append('dedup')
            if valid and target:scopes.append('standard')
            if diff:scopes.append('ambiguous')
            if not target:scopes.append('empty')
            if not valid:scopes.append('unresolved')
            seen.add(key)
            scores={}
            guard(row['loop']==row['dp'] and set(row)==set(HEADS))
            for head,u in row.items():
                gotpos=pos and [x[:2] for x in target]==[x[:2] for x in u]
                gotval=valid and [x[2:] for x in target]==[x[2:] for x in u]
                one=valid and len(u)==len(target) and all(v[3] in a[2:] for v,a in zip(u,target))
                correct=valid and target==u
                r=Counter(total=1,full=int(correct),spans=int(gotpos),values=int(gotval),one_value=int(one),
                          proposals=int(bool(u)),hit=int(correct and bool(u)),wrong=int(not correct and bool(u)),
                          missed=int(bool(target) and not u),empty_full=int(correct and not u))
                scores[head]=r
                for g in scopes:batches[g][head].update(r)
            for head,r in scores.items():
                pairs[head].update(gain=int(scores['loop']['full']>r['full']),loss=int(scores['loop']['full']<r['full']),
                    changed=int(row['loop']!=row[head]))
        for head,cnt in batches['all'].items():
            guard(cnt['full']==cnt['hit']+cnt['empty_full'])
            guard(batches['all']['loop']['full']-cnt['full']==pairs[head]['gain']-pairs[head]['loss'])
        report[lang]=dict(diagnostics=diag,pairs=pairs,groups=dict(batches))
    joint=all(v['groups']['all']['loop']['hit']>v['groups']['all']['longest']['hit'] and not v['pairs']['longest']['loss'] for v in report.values())
    return {**{k:v for k,v in z.items() if k!='output'},'report':report,'joint':joint}
if __name__=='__main__':print(json.dumps(measure(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
