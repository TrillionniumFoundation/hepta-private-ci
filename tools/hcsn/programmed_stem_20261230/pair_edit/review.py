"""Replay every changed non-null proposal under a non-promoting, published-data contract."""
from select_fields import *
from lineage_risk.lineage import Contract,Lineage,Receipt,REFUSE

def label(i):
    return LABELS[i] if i>=0 else REFUSE

def review(rows,title):
    lock=json.loads((HERE/'CHILD.json').read_bytes())
    parent=load()
    child=json.loads((HERE/'CHILD_WEIGHTS.json').read_bytes())
    require(digest(child)==lock['child'] and digest(parent)==lock['origin'])
    contract=Contract(title,'public-MASSIVE-1.1',mode='known')
    gate=Lineage(digest(parent),contract)
    number=gate.register(0,digest(parent),digest(child))
    to_grade=[]
    omissions=[]
    for key,s,target in rows:
        x=fold(s)
        a,b=[predict(encode(x,p),p) for p in (parent,child)]
        if a==b:
            continue
        if b<0:
            omissions.append(label(a)==target)
            continue
        gate.issue(gate.clock+1,number,key,label(a),label(b))
        to_grade.append((key,target if target in LABELS else REFUSE))
    for key,t in reversed(to_grade):
        gate.receive(Receipt(number,gate.clock+1,key,'test-'+key,contract.validator,'known',(t,)))
    state=gate.status(number)
    require(state['issued']==state['prefix']==len(to_grade) and not state['may_record_promotion'])
    anchor=gate.anchor()
    restored=Lineage.restore(gate.root,contract,gate.dump(),anchor)
    require(restored.status(number)==state)
    try:
        restored.promote(restored.clock+1,number)
    except ValueError:
        pass
    else:
        raise AssertionError('known labels cannot promote')
    restored.withdraw(restored.clock+1,number)
    require(restored.status(number)['stage']=='withdrawn' and restored.qualified_head==lock['origin'])
    return dict(proposals=state,excluded_new_refusals=len(omissions),excluded_old_correct=sum(omissions),
          recorded=anchor,after_withdrawal=restored.anchor(),head=restored.qualified_head,
          working=restored.working_head,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    u=read(sys.argv[1],'inputs')
    g=read(sys.argv[2],'grading')
    dev=[[i,s,t] for (i,_,s),(j,t) in zip(u,g['dev'],strict=True) if i==j]
    require(len(dev)==len(u))
    result={name:review(rows,name) for name,rows in [('dev',dev),('tw_test',g['held'])]}
    print(json.dumps(result,sort_keys=True,indent=1,allow_nan=False))
