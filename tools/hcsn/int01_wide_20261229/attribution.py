"""Isolate the PRED edit from recurrent history using exactly the same hidden vector."""
from pathlib import Path
import argparse
import json
from long_local import local,Q,need,canonical,sha,SIZES

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'research/hcsn_int01_wide_20261229'


def attribution(repo,assets,label):
    ref=json.loads((OUT/f'SWEEP_{label}.json').read_bytes())
    compare=[]
    def observe(i,parent,child,h,selected,readouts):
        old,first_id=readouts(parent,h)
        new,second_id=readouts(child,h)
        need((first_id,second_id)==(ref['records'][0]['heads'],ref['records'][16]['heads']),'heads')
        need(selected==(old if i<16 else new),'schedule')
        need(old[:8]+old[9:]==new[:8]+new[9:],'single effect')
        compare.append([old[8],new[8]])
    alt=local(repo,assets,ref['size'],tile=32,observer=observe)
    need(alt['records']==ref['records'],'tiled readback')
    return dict(size=ref['size'],records_sha256=sha(canonical(alt['records'])),tile_rows=32,
                pred_first_q24=compare,all_other_channels_equal=True,peak_bytes=alt['peak_bytes'],
                elapsed_micros=alt['elapsed_micros'],owner=False)


def attribution_check(data,ref):
    need(sha(canonical(ref['records']))==data['records_sha256'] and data['size']==ref['size']
         and data['all_other_channels_equal'] and not data['owner'] and data['tile_rows']==32,'physical coverage')
    pairs=data['pred_first_q24']
    need(len(pairs)==32 and all(len(p)==2 and all(type(x)==int and abs(x)<=8*Q for x in p) for p in pairs),
         'all paired samples')
    for i,(a,b) in enumerate(pairs):
        need((a if i<16 else b)==ref['records'][i]['scores_q24'][8],'selected readout')
    # Evaluate the ideal-valued affine prediction directly on the previously quantized score.
    def trunc(v):
        return (1 if v>=0 else -1)*(abs(v)//6)
    error=[b-trunc(3*a+2*Q) for a,b in pairs]
    # The two adjacent steps have equal inputs but different recurrent states.
    a,_=pairs[15]
    c,d=pairs[16]
    return dict(switched=sum(x!=y for x,y in pairs),all_other_equal=32*27,
                boundary_total_q24=d-a,boundary_state_under_parent_q24=c-a,
                boundary_edit_at_same_hidden_q24=d-c,
                cheap_postprocess_different=sum(x!=0 for x in error),cheap_max_units=max(map(abs,error)),
                local_untiled_seconds=ref['elapsed_micros']/1e6,local_tiled_seconds=data['elapsed_micros']/1e6,
                local_tiled_peak_bytes=data['peak_bytes'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('label',choices=['SMALL','HALF','ONE'])
    a=p.parse_args()
    print(json.dumps(attribution(a.repo,a.assets,a.label),indent=2))
