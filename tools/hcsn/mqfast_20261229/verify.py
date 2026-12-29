"""Recount the summaries, bind temporary arrays to public hashes, and test malformed cases."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import numpy as np

from ..multihop_20261229.facts import PINS,check,encode,decode as original_decode
from .extract import sha,SIZES,reference
from .sparse import get_cache,Kernel,addresses,decode


def reject(fn,*args):
    try:
        fn(*args)
    except (ValueError,TypeError):
        return
    raise ValueError('unexpected acceptance')


def bad_rows(meta,x,j):
    model=deepcopy(meta)
    rows=x.copy()
    if j=='duplicate':
        rows[0,:48]=rows[1,:48]
    elif j=='clock':
        rows[0,49]=np.nextafter(rows[0,49],np.float32(0))
    elif j=='empty':
        rows[0,50:]=0
    elif j=='reserved':
        rows[0,:32]=-abs(rows[0,:32])
    elif j=='bias':
        rows[0,48]+=1
    elif j=='cross_stage':
        rows[0,0]*=-1
    else:
        raise ValueError('test type')
    layer=model['per_layer'][0]
    layer[-1]=sha(rows[:layer[2]].data)
    model['weights_sha256']=sha(rows.data)
    reject(Kernel,model,rows)


def check_all(root,evidence,cache):
    tests={}
    cases=['duplicate','clock','empty','reserved','bias','cross_stage']
    for world in PINS:
        body=json.loads((root/f'{world}.json').read_bytes())
        ref=json.loads((evidence/f'E_{world}.json').read_bytes())
        q=body['english_queries']
        check(q['unique']==ref['distinct_inputs'] and q['admitted']+q['over_limit']+
              q['abstained']==q['heldout']==ref['heldout']['single']['n'],'queries')
        digests=set()
        for size in SIZES:
            result=body['sizes'][size]
            physical=result['physical']
            prior=reference(evidence,size,world)
            m=prior['metrics']
            check(physical['edited']==m['edited'] and physical['parent']==m['parent'] and
                  physical['physical_scalars']==m['scalars'] and physical['tensors']==m['tensors'],
                  'physical dimensions')
            check(all(result['structured'][k]==m[k] for k in ('state','heads','hidden')) and
                  result['structured_output_sha']==prior['digest'],'forward identity')
            check(not result['dictionary_disagreements'] and not result['english']['dictionary_disagreements'],
                  'semantic disagreements')
            if size=='0.1B':
                check(result['english']['resident']['sha256']==ref['forward'],'English receipt')
            digests.add(result['english']['admitted_sha256'])
            layers=physical['per_layer']
            d=physical['width']
            l=physical['layers']
            check(len(layers)==l and [r[2] for r in layers]==m['pages'],'occupancy')
            for idx,(j,g,n,res,nnz,active,idle,error,digest) in enumerate(layers):
                check(idx==j and g==4*j//l and 0<=n<=d and
                      nnz==res+active+idle and active==82*n and idle==2*(d-n) and
                      error<=.01 and len(digest)==64,'per-layer totals')
            check(sum(r[5] for r in layers)==4*body['keys']*82==physical['sparse_f32'] and
                  physical['sparse_bytes']==physical['sparse_f32']*4 and
                  sum(r[3] for r in layers)==m['reserved_nonzero'],'sparse size')
            meta,x,heads,bias=get_cache(cache/f'{size}_{world}.npz')
            check(meta['weights_sha256']==physical['weights_sha256'] and
                  [r[-1] for r in meta['per_layer']]==[r[-1] for r in layers],'payload identity')
            kernel=Kernel(meta,x)
            for bad in cases:
                bad_rows(meta,x,bad)
            for invalid in ([],[(0,(1,))],[(1,(1,)*5)],[(1,(0,))],[(1,())],[(1,(65536,))],
                            [(2**32,(1,))],[(True,(1,))],[(1,(False,))]):
                reject(kernel.run,invalid)
            probes=[(2**32-1,(65535,)*4),(123,(1,2)),(771,(8,9,10))]
            check(np.array_equal(addresses(probes),encode(probes)[:,0,:225]),'address encoding')
            h,_=kernel.run(probes,trace=True)
            check(decode(h,probes)==original_decode(h[:,None],probes),'decode')
            tests[f'{size}_{world}']=dict(bad_fields=len(cases),bad_inputs=9,
                                          physical_match=True,resident_bytes=x.nbytes+kernel.index_bytes)
        check(len(digests)==1,'admitted output identity')
    return tests


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('root','evidence','cache'):
        parser.add_argument(name,type=Path)
    print(json.dumps(check_all(**vars(parser.parse_args())),indent=2,sort_keys=True))
