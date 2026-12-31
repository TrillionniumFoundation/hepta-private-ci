"""Offline checker for public aggregate receipts, independent of Android tools."""
import json,hashlib,sys
from pathlib import Path
BASE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def check(root):
    a={n:json.loads((root/(n+'.json')).read_bytes())for n in ['phone','build','numeric']}
    p,m,c=a['phone'],a['build'],a['numeric']
    assert p['success'] and not p['error'] and p['uninstalled'] and p['signed_digest_verified']
    assert p['one_ready'] and p['test_only'] and (p['api'],p['abi'],p['hardware'])==(37,'x86_64','Droidloom')
    assert p['permissions']==m['permissions']==0 and m['signature_verified']
    assert p['apk_sha256']==m['sha256'] and p['driver']==sha((root/'pixel_probe.py').read_bytes())
    for n,v in m['sources'].items():
        if n=='lease.dat':assert v==c['sha256']
        else:assert '/'not in n and sha((root/n).read_bytes())==v
    assert c['java_source']==m['sources']['Lease.java']
    assert c['numbers']==510*2*499 and max(c['max_abs'].values())<1e-11
    assert c['bad_input_or_hash_rejections']==6
    assert all(c['head_case'][k]['pairs']==v for k,v in zip(('parent','joint','hidden','restored'),[128,510,510,128]))
    assert c['head_case']['hidden']['min_abs']>max(c['max_abs'].values())
    assert c['head_case']['joint']['min_abs']>max(c['max_abs'].values())
    assert set(p['phases'])==set(['ingest','interrupt','undo','read'])
    views=touches=0
    for phase,d in p['phases'].items():
        assert d['private_presentation']==1 and d['pixel_frames']==d['frames'] and not d['fallback_reason'] and not d['view_frames']
        views+=d['pixel_frames'];touches+=d['touches']
        db=bytearray()
        for t in range(12):
            a,b=divmod(t%4,2)
            for k in range(4):
                seq=11 if k in (0,3) else (a+1)*10+(b+1)
                db.extend((4*t+k,seq,1)if phase in ['ingest','interrupt']else (4*t+k,0,2))
        assert sha(db)==d['ordered_sqlite_sha256']
    i,r,u,z=(p['phases'][s]for s in ['ingest','interrupt','undo','read'])
    assert i['numeric']==c['decimal6_digest'] and i['model']==c['sha256']
    assert i['saves']==i['recall']==i['blocked']==i['retried']==r['rolled']==u['undo']==u['stale']==z['frames']==48
    assert views==840 and touches==336
    b=i['behavior']
    assert [b[k]for k in ['base','joint','hidden','restored']]==[3,12,12,3]
    assert [b[k]for k in ['changed_pairs','changed_first','changed_second','same_layout']]==[9,6,6,36]
    assert [b[k]for k in ['writes','steps','renewals']]==[432,960,48]
    assert all(x[1:]==[12,240]for x in c['arm_counts_pair_renewal_steps'])
    assert [x[0]for x in c['arm_counts_pair_renewal_steps']]==[3,12,12,3]
    return dict(ordered_tasks=12,writes=i['saves'],window_frames=views,touches=touches,paired_changed=b['changed_pairs'],
                exact=[b[k]for k in ['base','joint','hidden','restored']],undo=u['undo'],verified=True,uninstalled=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(check(BASE),sort_keys=True))
