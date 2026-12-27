"""Run the pinned HIA shared object in the read-only simulator on x86-64 Linux."""
from support import *
import base64,ctypes,platform,tempfile
def run():
    loc=D/'hia'
    read=lambda n:json.loads((loc/(n+'.json')).read_text())
    srv=read('service')
    result=lambda name:srv[name]['response']['response']['result']
    for n in srv:assert srv[n]['response']['response']['status']=='completed'
    ref=result('quevaluate');ev=read('evaluation');meas=read('meas')
    assert sha((loc/'meas.json').read_bytes())==ref['measurements']['sha256']
    assert sha((loc/'evaluation.json').read_bytes())==ref['evaluation_receipt']['sha256']
    assert sha((loc/'workload.json').read_bytes())==meas['workload']['sha256']
    assert sha((loc/'program.hia').read_bytes())==result('hsrcartifact')['artifact']['sha256']
    for c in result('qunative')['checks']:assert c['status']=='proved'
    art=base64.b64decode((loc/'native.b64').read_bytes(),validate=True)
    assert sha(art)==ref['candidate_artifact']['sha256']==result('quemit')['native_artifact']['sha256']=='e2a7fba4e51f61939878d013d2a3d9a4d1b754ea376f45feb3b4f3a51a24fb80'
    assert platform.machine()=='x86_64' and platform.system()=='Linux'
    with tempfile.TemporaryDirectory() as tmp:
        so=Path(tmp)/'route.so';so.write_bytes(art)
        gate=ctypes.CDLL(str(so)).route_next
        gate.argtypes=[ctypes.c_uint32,ctypes.c_uint32,ctypes.c_uint8]
        gate.restype=ctypes.c_uint8
        cases=read('workload')['cases']
        assert len(cases)==len(meas['observations'])==64
        for case,z in zip(cases,meas['observations']):
            a=case['arguments']
            assert a==z['arguments']
            value=gate(*a)
            assert [value]==case['expected']['values'] and value==support(*a)
            for k in ('candidate_native','baseline_native','baseline_vm','candidate_vm'):
                assert z[k]['status']=='returned' and z[k]['values']==[value]
        inv,city=load_inventory()
        graph=prune(inv,True);ag=Counter();decisions=[];ranges=Counter()
        for split,v in sorted(read_metrics().items()):
            total=Counter()
            for r in orders(city,split):
                flags=tuple(int(r[:2] in g) for g in graph)
                chosen={}
                for phase in (0,1):
                    k=gate(*flags,phase)
                    decisions.append([*flags,phase,k])
                    ranges[str((*flags,phase))]+=1
                    if k==0:break
                    chosen[k-1]=query(inv,k-1,r)
                    if k==2 or chosen[k-1][0]!=None:break
                # Counterfactual tool results and original branches are evaluated only after the action.
                both=[query(inv,k,r)for k in (0,1)]
                assert chosen==policy(flags,lambda k:both[k])
                default=policy((1,1),lambda k:both[k])
                live=lambda z:{k:t for k,t in z.items()if t[0] is not None}
                assert live(chosen)==live(default)
                total.update(item([both],[chosen]))
                ag.update(default_calls=len(default),route_inputs=1)
            assert dict(total)==v['time']
            ag.update(total)
        out=dict(native_sha=sha(art),source_sha=sha((loc/'program.hia').read_bytes()),equivalence_cases=len(cases),
                 route_next_calls=len(decisions),invocations_by_input=dict(ranges),totals=dict(ag),
                 action_sha=sha(json.dumps(decisions,separators=(',',':'))))
        print(out)
        (loc/'native_run.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
def read_metrics():return json.loads((D/'support_result.json').read_text())
if __name__=='__main__':run()
