"""Native compilation, edits, sealed-action replay and the 352-world contrast."""
import tempfile,sys,json
from pathlib import Path
from native import Kernel,sha,ensure,ROOT
from solver import solve,profiles,base,GUARD,read,table,objective,saved_profile
from tests import tests
from develop import install
from teach import Cell,bits,undo,load
from protocol import dump
from world import check

def lock():
    check()
    for path in (GUARD,GUARD.parent/'policy_teacher'):
        for n,h in read(path/'MANIFEST.json').items():ensure(sha((path/n).read_bytes())==h)
def exercise(k):
    lock()
    old=base(0,'never_repeat')
    programs=read(GUARD/'PROGRAMS.json')
    trace=read(GUARD/'DEVELOPMENT.json')
    original=read(GUARD/'BANKS.json')
    validation=tests(k,old)
    cell=Cell(2048)
    bank,tx=install(cell,old)
    ensure(bank==original[0])
    reports={}
    receipts=[]
    def change(name,before,after,report):
        ensure(bits(cell)[0]==before)
        update=k.rewrite(before,before,report['tokens'],report['fee'])
        ensure(update['weights']==after and update['restore']==before)
        ensure(update['changed']==report['columns'])
        # Exactly one less than the actual cost cannot overwrite current or expected parent.
        if update['fee']:
            try:k.rewrite(before,before,report['tokens'],report['fee']-1)
            except ValueError as e:ensure(str(e)=='fee cap')
            else:raise AssertionError('write above cap')
        snapshot,receipt=install(cell,update['weights'])
        ensure(snapshot['flips']==update['fee'])
        ensure(load(snapshot)==after)
        reports[name]=dict(meta=report,bank=snapshot,restore=update['restore'])
        receipts.append((name,receipt))
        return snapshot
    def rollback():
        name,receipt=receipts.pop()
        rec=reports[name]
        now=bits(cell)[0]
        expected=load(rec['bank'])
        data=rec['meta']
        failed=expected.copy()
        failed[-1]^=1
        try:k.rewrite(now,failed,rec['restore'],data['fee'],True)
        except ValueError:pass
        else:raise AssertionError('stale child')
        reverse=k.rewrite(now,expected,rec['restore'],data['fee'],True)
        ensure(reverse['fee']==data['fee'] and reverse['restore']==expected)
        undo(cell,*receipt)
        ensure(bits(cell)[0]==reverse['weights'])
    target,meta=solve(k,old)
    ensure(target==programs['best_compatible'])
    change('direct',old,target,meta)
    rollback()
    parent=old
    for i,r in enumerate(trace['stages'],1):
        # Replay the historical aggregate logs, never the source answers.
        weights=objective(r['hist'],table(parent))
        child,info=solve(k,parent,locked=r['prefix'],weights=weights,endpoint=target)
        key='s%d'%i
        ensure(child==programs[key])
        c,n,t=r['plan']['objective']
        ensure(info['value']==[-c,-n,t])
        actual=change(key,parent,child,info)
        ensure(actual==original[i])
        parent=child
    while receipts:rollback()
    print('All historical programs, fees, native weights and reverse edits matched',flush=True)
    # A first-query threshold fault may fire at different steps in parent and child.
    dual,both=solve(k,old,dual=True)
    ensure(dual is not None)
    change('dual',old,dual,both)
    rollback()
    # Can one further program simultaneously dominate both the old and already issued single-slot program?
    bridge,meet=solve(k,old,dual=True,also=target)
    if bridge is not None:
        change('bridge',old,bridge,meet)
        rollback()
    profile={name:profiles(words,True) for name,words in [('old',old),('single',target),('dual',dual)]}
    if bridge is not None:profile['bridge']=profiles(bridge,True)
    gain={}
    for a,u in profile.items():
        for b,v in profile.items():
            if a<b:continue
            if a==b:continue
            gain[a+' to '+b]=dict(slot=saved_profile(u[:112],v[:112]),threshold=saved_profile(u[112:],v[112:]))
            gain[b+' to '+a]=dict(slot=saved_profile(v[:112],u[:112]),threshold=saved_profile(v[112:],u[112:]))
    witness={k:v[112+4] for k,v in profile.items()}
    ensure(witness['old']['pred']==witness['dual']['pred']==4 and witness['single']['pred']==None)
    undo(cell,*tx)
    return dict(negative_tests=validation,comparisons=gain,bridge_search=meet,
                threshold0_class4=witness,reports=reports,initial=bank)
def execute(deps,out):
    with tempfile.TemporaryDirectory(dir=ROOT) as w:
        k=Kernel(deps,w)
        data=exercise(k)
        dump(out/'BUILD.json',k.build)
        dump(out/'RECORD.json',data)
        return data
if __name__=='__main__':
    result=execute(sys.argv[1],ROOT)
    print('Bridge',result['bridge_search'].get('value'))
    print('Dual',result['comparisons']['old to dual'])
