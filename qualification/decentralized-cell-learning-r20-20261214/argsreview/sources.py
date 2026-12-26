"""Offline channel audit. Inputs remain local and only counters are emitted."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'arguments').is_dir() else D.parent/'r20'
sys.path.insert(0,str(R/'arguments'))
from experiment import (Path,np,d,sys,TOOLS,N,json,hashlib,split,meta,sha,Counter,defaultdict,aggregate,
                        load,extract,fit,key,modal,rules,calls)
from spans import visible
from guard import Bound
from prefix import counts,sign_count,tokenize
def archives(tau):
    for name,item in sorted(meta['archives'].items()):
        raw=(tau/item['path']).read_bytes()
        assert sha(raw)==item['sha256']
        for sim in json.loads(raw)['simulations']:
            yield name.split('_')[0],sim['messages']

def audit_roles(tau):
    counts=Counter();patterns=defaultdict(lambda:defaultdict(Counter))
    i=0
    for domain,msgs in archives(tau):
        u=[];v=[];responses=set();seen=set()
        expected=calls(msgs)[:-1]
        if any(m['role']=='tool' and m.get('error')for m in msgs):
            dropped=[m for m in msgs if m['role']!='tool' or not m.get('error')]
            for a,b in list(zip(visible(msgs),visible(dropped),strict=True))[:-1]:
                assert a[:2]==b[:2]
                counts.update(changed_after_error=int(a[2]!=b[2]))
        j=-1
        for msg in msgs:
            role=msg['role']
            if role=='assistant':
                for c in msg.get('tool_calls')or []:
                    token=c.get('id')
                    counts.update(calls=1,call_id=int(bool(token)),reused=int(token in seen))
                    if token:seen.add(token)
            if role=='tool':
                token=msg.get('id')
                counts.update(results=1,result_id=int(bool(token)),matched=int(token in seen),duplicate=int(token in responses),
                            unmatched=int(token not in seen),error=int(bool(msg.get('error'))),
                            requested_by_agent=int(msg.get('requestor')=='assistant'))
                if token:responses.add(token)
            if role in ('user','tool'):v.append((role,msg['content']))
            if role=='user':
                u.append(msg['content']);j+=1
                if j<len(expected):
                    assert TOOLS[d.y[i]]==(expected[j][0]if expected[j] else '')
                    for label,seq in [('user',u),('user_tool',v)]:
                        digest=sha(json.dumps([domain,seq],sort_keys=True).encode())
                        patterns[label][digest][d.X[i].tobytes()]+=1
                    i+=1
    assert i==N
    rows={}
    for label,groups in patterns.items():
        repeated=[g for g in groups.values()if sum(g.values())>1]
        conflicts=[g for g in repeated if len(g)>1]
        rows[label]=dict(prefixes=len(groups),repeated=len(repeated),conflicts=len(conflicts),
                        affected=sum(sum(g.values())for g in conflicts),
                        unavoidable=sum(sum(g.values())-max(g.values())for g in conflicts))
    return dict(channels=counts,states=rows)
if __name__=='__main__':
    print(json.dumps(audit_roles(Path(sys.argv[1])),sort_keys=True,indent=2))
