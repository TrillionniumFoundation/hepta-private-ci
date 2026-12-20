"""Check data binding and official HIA service receipts. Native replay is explicit."""
from compile import *
import base64,ctypes,platform,tempfile,sys
from contextlib import contextmanager
PIN=['17a551f3592b8946815bb3f80fc8e7bceb3a59352e8460358b71b3df9a6e4724','999abff45407c5b3ce7e6f9a07a96b7755ca414fa1b01030ab043cc517621359']
def read(k):return json.loads((P/(k+'.json')).read_bytes())
def verify():
    s=read('service')
    assert all(v['response']['status']=='completed'for v in s.values())
    get=lambda k:s[k]['response']['result']
    check=lambda k:sha((P/k).read_bytes())
    for file,body in generate().items():assert (P/file).read_bytes()==body.encode()
    ev=get('evaluation');meas=read('measure');meta=read('eval')
    assert check('eval.json')==ev['evaluation_receipt']['sha256']
    assert check('measure.json')==ev['measurements']['sha256']
    assert check('workload.json')==meas['workload']['sha256']==get('workload')['artifact']['sha256']
    assert meta['planned_workload_complete'] and not meta['adopted'] and not meta['net_optimization_benefit_proved']
    assert meas['metric']=='artifact_bytes' and meas['outcome']==ev['outcome']=='unchanged'
    assert len(meas['observations'])==len(read('workload')['cases'])==64
    for a,b in zip(meas['observations'],read('workload')['cases']):
        assert a['arguments']==b['arguments']
        assert all(a[k]['status']=='returned' and a[k]['values']==b['expected']['values']for k in ('baseline_native','baseline_vm','candidate_native','candidate_vm'))
    artifacts=[]
    for k,role,pin in zip(['flat','factored'],['baseline','candidate'],PIN):
        binary=base64.b64decode((P/(k+'.b64')).read_bytes(),validate=True)
        assert sha(binary)==pin==ev[role+'_artifact']['sha256']==get(k+'emitv1')['native_artifact']['sha256']
        assert int(meas[role+'_value'])==len(binary)
        assert check(k+'.hia')==get(k)['artifact']['sha256']
        assert get(k+'candidatev1')['candidate']['sha256']==meta[role+'_core_sha256']
        assert s[k+'candidatev1']['request']['change']['source']==get(k)['artifact']
        assert s[k+'nativev1']['request']['subject']['native_artifact']['sha256']==pin
        claims=get(k+'nativev1')['checks']
        assert {r['claim']for r in claims}=={'core_admission','encoding_check','lowering_refinement'}
        assert all(r['status']=='proved'for r in claims)
        artifacts.append(binary)
    return artifacts
@contextmanager
def native():
    assert platform.machine()=='x86_64' and platform.system()=='Linux'
    with tempfile.TemporaryDirectory()as t:
        gates=[]
        for j,b in enumerate(verify()):
            p=Path(t)/f'cell{j}.so';p.write_bytes(b)
            g=ctypes.CDLL(str(p)).cell_slot
            g.argtypes=[ctypes.c_uint8,ctypes.c_uint8];g.restype=ctypes.c_uint8
            gates.append(g)
        yield gates
def allpairs():
    expected=bytes(([[1,2,3,4,5],[6,7,7,8,9]][d][t]if d<2 and t<5 else 0)for d in range(256)for t in range(256))
    with native()as gates:
        for g in gates:assert bytes(g(d,t)for d in range(256)for t in range(256))==expected
    return dict(domain=len(expected),valid=sum(bool(x)for x in expected),sha256=sha(expected),calls=len(expected)*2)
if __name__=='__main__':
    verify()
    if '--native'in sys.argv:print(allpairs())
    print('HIA dispatch verified')
