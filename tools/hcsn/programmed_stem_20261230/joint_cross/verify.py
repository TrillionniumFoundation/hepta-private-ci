"""Audit the complete return chain. This verifier is offline."""
from pathlib import Path
import hashlib,json,sys,math
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from bridge import encode,decode
from chain import script
def h(b):return hashlib.sha256(b).hexdigest()
def get(n):return json.loads((D/n).read_bytes())
def verify(calc,phone):
    assert calc['action']['calc_results']==[x[-1] for x in get('../joint_hosts/CASES.json')['cases']]
    wanted=encode(calc)
    assert get('TRANSFER.json')['digits']==wanted
    assert decode(wanted)==calc['action']['calc_results'] and h(wanted.encode())==phone['input_digest']
    assert phone['success'] and phone['signed_digest_verified'] and phone['permissions']==0
    assert phone['uninstalled'] and phone['temporary_files_removed'] and not phone['error']
    assert phone['hardware']=='Droidloom' and phone['api']==37 and phone['abi']=='x86_64'
    phases=phone['phases']
    totals=[0,0]
    for k,n,f in [('ingest',192,383),('interrupt',32,64),('undo',64,96),('read',0,32)]:
        m=phases[k]
        raw=[]
        for j in range(32):
            seq=(int(wanted[2*j])+1)*10+int(wanted[2*j+1])+1
            raw.extend((j,seq,1) if k in ('ingest','interrupt') else (j,0,2))
        assert h(bytes(raw))==m['state']
        assert not m['view_frames'] and not m['fallback_reason'] and m['private_presentation']==1
        assert m['frames']==m['pixel_frames']==f and m['touches']==n
        totals[0]+=f;totals[1]+=n
    z=phases['ingest']
    assert z['saves']==z['retried']==z['recall']==z['blocked']==phases['interrupt']['rolled']==32
    assert phases['undo']['undo']==phases['undo']['stale']==32
    assert z['last_only']==sum(wanted[j]==wanted[j+1] for j in range(0,len(wanted),2))
    return totals

def review():
    c,p=get('CALC.json'),get('ANDROID.json')
    for k,v in get('BUILD.json')['sources'].items():assert h((D/k).read_bytes())==v
    totals=verify(c,p)
    corrupt=[]
    for kind in ['bad_sheet','bad_document','wrong_input','no_cleanup','fallback','touch','version','undo','rolled','not_signed']:
        a,b=get('CALC.json'),get('ANDROID.json')
        m=b['phases']
        if kind=='bad_sheet':a['action']['calc_results'][1]='0'
        if kind=='bad_document':a['action']['xedit_results'][1]='0'
        if kind=='wrong_input':b['input_digest']=h(b'')
        if kind=='no_cleanup':b['uninstalled']=False
        if kind=='fallback':m['ingest']['view_frames']=1
        if kind=='touch':m['ingest']['touches']-=1
        if kind=='version':m['interrupt']['state']=m['undo']['state']
        if kind=='undo':m['undo']['stale']=31
        if kind=='rolled':m['interrupt']['rolled']=31
        if kind=='not_signed':b['signed_digest_verified']=False
        try:verify(a,b)
        except AssertionError:corrupt.append(kind)
    assert len(corrupt)==10
    return dict(office_program=h(script().encode()),frames=totals[0],inside_app_touches=totals[1],
      tasks=16,boards=32,saved=32,restored_before_undo=32,rejected_receipts=corrupt,
      independent_business_verification=False,real_phone=False)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(review(),indent=1,sort_keys=True))
