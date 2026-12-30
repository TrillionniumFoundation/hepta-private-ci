"""Ephemeral feature bank. Check every test prediction against prior locks."""
from pathlib import Path
import json,sys,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import command_native as c
from command_native import check,lock_weights,file_sha,g
BASE='eb176d85dd1fa8a74e1fd0327ac682b362165eef2f64982a9b23786b1c77e794'
def bank(source,sealed,out):
    t=time.monotonic()
    check(file_sha(sealed/'seal.json')==BASE,'origin')
    m=json.loads((sealed/'seal.json').read_bytes())
    check(m['sources']==c.sources(),'code')
    check(file_sha(sealed/'matrices.npz')==m['model_file'] and file_sha(sealed/'votes.npz')==m['votes'],'frozen')
    lists=c.load_lists(source)
    check(c.identity(lists)==m['split'],'members')
    data=c.load_audio(source,lists)
    pack={}
    for part in ('validation','testing'):
        ids=lists[part]
        x,old=c.features([data[n] for n in ids])
        pack[part]=x
        pack[part+'_truth']=c.truth(ids)
        _,who=np.unique(list(map(c.speaker,ids)),return_inverse=True)
        pack[part+'_who']=who
    with np.load(sealed/'votes.npz',allow_pickle=False) as v,np.load(sealed/'matrices.npz',allow_pickle=False) as w:
        check(np.array_equal(v['old'],old),'old prefix')
        verify=0
        for k in w.files:
            s=(pack['testing']@w[k].T).argmax(1)
            check(np.array_equal(s,v[k]),'reference scores')
            verify+=len(s)
        seen={row.tobytes() for row in v['validation']}
        keep=[]
        for row in v['testing']:
            key=row.tobytes()
            keep.append(key not in seen)
            seen.add(key)
        pack['keep']=np.array(keep)
        pack['origin']=w['negative1']
    check(sum(keep)==3999,'exposure')
    out.mkdir(mode=0o700)
    lock_weights(out/'assets.npz',pack)
    receipt=dict(script=file_sha(Path(__file__)),source=c.PIN,base=BASE,rows=verify,
        bank=file_sha(out/'assets.npz'),seconds=time.monotonic()-t)
    with (out/'meta.json').open('x') as f:json.dump(receipt,f,sort_keys=True)
    return dict(pin=file_sha(out/'meta.json'),receipt=receipt)
def read(path,pin):
    check(file_sha(path/'meta.json')==pin,'lock')
    m=json.loads((path/'meta.json').read_bytes())
    check(m['script']==file_sha(Path(__file__)) and m['base']==BASE and m['bank']==file_sha(path/'assets.npz'),'integrity')
    return np.load(path/'assets.npz',allow_pickle=False)
if __name__=='__main__':print(json.dumps(bank(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
