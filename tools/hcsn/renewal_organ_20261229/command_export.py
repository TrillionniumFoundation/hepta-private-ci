"""Portable full-weight overlay for the verified split route, in canonical key order."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from command_route import file_sha,check,all_keys
def export(folder,pin):
    check(file_sha(folder/'seal.json')==pin,'pin')
    m=json.loads((folder/'seal.json').read_bytes())
    check(file_sha(folder/'routes.npz')==m['tables'],'lock')
    with np.load(folder/'routes.npz',allow_pickle=False) as z:
        names=('global','nested_winner','nested_ordered')
        rows={k:z[k+'_body'][-1] for k in names}
        for k in names:
            keys=all_keys(k.removeprefix('nested_'))
            check(z[k+'_keys'].tolist()==keys and rows[k].shape==(len(keys),10),'shape')
            check(abs(rows[k]).max()<=2**31,'q31')
        check(np.array_equal(rows['nested_ordered'],z['ordered_body'][-1]),'identity')
    return dict(origin='negative1',rank='integer_descending_stable',key='10*first+second',
       pin=pin,source=m['tables'],qbits=31,assignment='replace final column in canonical route order',
       weights={k:v.tolist() for k,v in rows.items()})
if __name__=='__main__':print(json.dumps(export(Path(sys.argv[1]),sys.argv[2]),sort_keys=True))
