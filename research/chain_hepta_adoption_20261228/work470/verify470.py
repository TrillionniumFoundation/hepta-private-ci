"""Standard-library schedule reconstruction and optional checks of original CPU observations."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
from itertools import islice,accumulate
from hashlib import sha256
from bisect import bisect_right
import argparse
import base64
import json
import runpy
import struct
import zlib

HERE=Path(__file__).resolve().parent
FILES={
    'wire470.py':'51a5494b0d9c345e646a85923e3258f1e934dc4b68357dcbf95d3232c6c43e51',
    '../work442/reference442.json':'1e43cc66e809f07434e42f0516d1a4b9f2e78d1e16c36ee64d46e98f354e8e7b',
    '../work442/source442.json':'327cea9a1d7624ed793073ca6c9f1aac62c567cc59f687d903bc1c6b3f040b2e',
    '../work451/verify451.py':'3d0738eb3272c95f0c10346bf2ca7523de006abfe9dda9e2317cb10a3f133f20',
    '../work464/projection464.json':'8bb5297b516c2f94646cca413335b1b68a35b21e5863116a51eb3c3bd43d810d'}
MODES={'A':(8,256,100),'B':(32,64,100),'C':(8,64,400)}
SEEDS=(2963,2965,2967)
HORIZON=204800
def need(x,tag):
    if not x: raise ValueError(tag)
def sha(x):
    return sha256(x).hexdigest()
def hist(data):
    counts=Counter(data)
    return [counts[n]for n in range(max(counts)+1)]

def load():
    files={name:(HERE/name).read_bytes()for name in FILES}
    need(all(sha(v)==FILES[k]for k,v in files.items()),'fixed file')
    w=runpy.run_path(str(HERE/'wire470.py'))
    p=runpy.run_path(str(HERE/'../work451/verify451.py'))
    src=json.loads(files['../work464/projection464.json'])
    parent=json.loads(files['../work442/source442.json'])
    common={x['name']:x['sha256']for x in parent if x['name']in src['source_hashes']}
    need(sorted(common)==['config.py','corpus.py','decode.py','memory_profiles.py','model.py','text_models.py','train_text.py']
         and all(src['source_hashes'][name]==digest for name,digest in common.items()),'seven shared source files')
    protocol=src['freeze']
    need(w['BOOK']==protocol['training_source_sha256']==p['BODY'] and w['SEEDS']==tuple(protocol['seeds'])==SEEDS,'edition and seeds')
    lengths=json.loads(files['../work442/reference442.json'])['chapter_bytes']
    need(w['DIMS']==tuple(lengths[:8])==p['LENGTHS'][:8],'training geometry')
    need(len(src['rows'])==12 and len(protocol['arms'])==4,'upstream denominator')
    return w,p,src

def schedule(seed,w,p):
    dims=w['DIMS']
    edges=list(accumulate(n-256 for n in dims))
    pos=list(islice(p['draws'](seed,edges[-1]),800))
    expected=w['witness'](seed)
    order=sha256(b'PG11-position-v1\0'+bytes.fromhex(w['BOOK']))
    windows=[]
    for i,v in enumerate(pos):
        j=bisect_right(edges,v)
        off=v-(edges[j-1]if j else 0)
        order.update(struct.pack('>IBBII',i//8+1,i%8,j+1,off,256))
        need((j,off)==w['split'](v) and 0<=off<dims[j]-256,'sample coordinates')
        windows.append((j,off))
    need(order.hexdigest()==expected['locations'] and p['tape'](pos)==expected['starts'],'stream order')
    need([p['tape'](pos[:200*i])for i in (1,2,3,4)]==expected['starts_prefixes'],'25-step checkpoints')
    return windows,expected

def visits(windows,dims):
    # Each coordinate denotes a chapter target at local byte offset k+1.
    spans=[[0]*n for n in dims]
    for j,k in windows:
        spans[j][k]+=1
        spans[j][k+256]-=1
    hit=[]
    for row in spans:
        q=list(accumulate(row))
        need(q[-1]==0,'interval coverage')
        hit.append(q[:-1])
    return hit

def per_mode(windows,dims,mode,reference):
    rows,width,n=MODES[mode]
    starts=[(j,x+y)for j,x in windows for y in range(0,256,width)]
    boundaries=[0]+list(accumulate(d-1 for d in dims))
    counts=[0]*boundaries[-1]
    trajectory=sha256()
    calls=sha256()
    overlap=[]
    for begin in range(0,len(starts),rows):
        group=starts[begin:begin+rows]
        need(len(group)==rows,'full updates')
        addresses=[]
        for ch,k in group:
            need(0<=k<dims[ch]-width,'no cross-chapter window')
            first=boundaries[ch]+k
            addresses.extend(range(first,first+width))
        # Compare every occurrence, not only its count or digest.
        coarse=begin*width//256
        expected=[]
        for j,start in windows[coarse:coarse+rows*width//256]:
            a=boundaries[j]+start
            expected.extend(range(a,a+256))
        need(addresses==expected,'original row order')
        for x in addresses:
            counts[x]+=1
        # No structural separators in trajectory. Calls bind the actual shape.
        payload=struct.pack('>%dI'%len(addresses),*addresses)
        trajectory.update(payload)
        calls.update(struct.pack('>HH',rows,width)+payload)
        overlap.append(len(addresses)-len(set(addresses)))
    need(counts==reference and len(overlap)==n and sum(counts)==HORIZON,'histogram and update budget')
    unique=sum(x>0 for x in counts)
    same_context=len(set(starts))*width
    return dict(rows=rows,width=width,calls=n,updates=n,targets=sum(counts),targets_per_update=rows*width,
                evaluation_update_order=[n*i//4 for i in range(5)],resets=len(starts),
                unique_rows=len(set(starts)),same_position_and_context_length_repeats=HORIZON-same_context,
                additional_distinct_context_lengths=same_context-unique,
                history_including_predictor_max=width,history_including_predictor_mean=(width+1)/2,
                history_pairs=len(starts)*width*(width+1)//2,visits_with_more_than_64_predictors=len(starts)*max(0,width-64),
                duplicate_targets_within_updates=sum(overlap),repeat_updates_for_positions=HORIZON-unique-sum(overlap),
                updates_with_repeats=sum(x>0 for x in overlap),worst_same_update_duplicates=max(overlap),
                flattened_target_id=trajectory.hexdigest(),update_layout_id=calls.hexdigest())

def layout(dims):
    # Each length-256 row contributes four length-64 reset rows.
    multiplicity=Counter()
    for d in dims:
        for x in range(d-64):
            multiplicity[sum(0<=x-t<d-256 for t in (0,64,128,192))]+=1
    total=sum(multiplicity.values())
    slots=sum(v*k for k,v in multiplicity.items())
    tv=sum(abs(Fraction(k,slots)-Fraction(1,total))*v for k,v in multiplicity.items())/2
    need(total==103557 and slots==4*102021 and multiplicity[4]==100485,'length-dependent starts')
    return dict(length_64_starts=total,slots=slots,addresses_by_preimages={str(k):v for k,v in sorted(multiplicity.items())},
                distance_from_uniform64_exact=str(tv),distance_from_uniform64=float(tv))

def reconstruct():
    w,p,src=load()
    dims=w['DIMS']
    rows=[]
    all_counts=[]
    for seed in SEEDS:
        prior=[r for r in src['rows']if r['seed']==seed]
        need(sorted(r['arm']for r in prior)==sorted(src['freeze']['arms']) and
             all(r['training_steps']==100 and r['target_updates']==HORIZON for r in prior),'upstream arms')
        digests={r['batch_stream_sha256']for r in prior}
        need(len(digests)==1 and len(bytes.fromhex(next(iter(digests))))==32,'P464 labels')
        windows,ids=schedule(seed,w,p)
        chapter_visits=visits(windows,dims)
        counts=sum(chapter_visits,[])
        all_counts.append(counts)
        seen=len(counts)-counts.count(0)
        modes={key:per_mode(windows,dims,key,counts)for key in MODES}
        need(len({r['flattened_target_id']for r in modes.values()})==1,'same occurrence sequence')
        need(len({r['update_layout_id']for r in modes.values()})==3,'changed layout')
        rows.append(dict(**ids,upstream_xy=next(iter(digests)),upstream_arms=len(prior),
                         per_chapter_covered=[sum(x>0 for x in row)for row in chapter_visits],
                         positions_seen=seen,visits_after_first=HORIZON-seen,histogram=hist(counts),modes=modes))
    union=[sum(q)for q in zip(*all_counts)]
    by_seeds=[sum(x>0 for x in q)for q in zip(*all_counts)]
    return dict(schema='P470-indices-v1',fixed=FILES,book=w['BOOK'],chapter_pins=w['CHAPTERS'],
                symbols_per_stream_plane=HORIZON,int64_plane_pair_bytes=16*HORIZON,total_target_positions=len(union),
                parent_starts=w['BOUND'],subdivision=layout(dims),seeds=rows,
                multi_seed_position_histogram=hist(by_seeds),total_visits_histogram=hist(union),
                unique_positions_across_seeds=len(union)-union.count(0),mode_comparison=dict(
                    context_length_changes_A_B=HORIZON*3//4,context_length_changes_B_C=0,
                    visits_in_later_subupdates_C=HORIZON*3//4,training_targets_per_validation_interval=51200),
                reads_original_text=False)

def check_witness(wit,index):
    need(wit['schema']=='P470-v1' and wit['program']==FILES['wire470.py'] and
         wit['book']==index['book'] and wit['chapters']==index['chapter_pins'],'witness provenance')
    need(tuple(w['seed']for w in wit['rows'])==SEEDS,'three source schedules')
    output=[]
    for item,ref in zip(wit['rows'],index['seeds']):
        need(all(item[k]==ref[k]for k in ('starts','locations','starts_prefixes')),'on-book start identities')
        need(item['canonical_xy']==ref['upstream_xy'],'on-book canonical pairing')
        need(item['raw_c']!=item['canonical_xy'] and len(bytes.fromhex(item['raw_c']))==32,'C interleaving')
        output.append(dict(seed=ref['seed'],canonical_xy=item['canonical_xy'],raw_c=item['raw_c'],
                           upstream_matches=ref['upstream_arms']))
    return output

def inspect(rows,index,witness=None):
    references={r['seed']:r for r in index['seeds']}
    checks=[]
    for n,row in enumerate(rows):
        s,k=row['seed'],row['mode']
        ref=references[s]
        result={field:row.get(field)==ref[field]for field in ('starts','locations','starts_prefixes')}
        result.update({name:row.get(name)==ref['modes'][k][name]for name in ('calls','updates','targets')})
        result['canonical_xy']=row.get('canonical_xy')==ref['upstream_xy']
        if k!='C':
            result['raw_xy']=row.get('raw_xy')==ref['upstream_xy']
        elif witness:
            result['raw_xy']=row.get('raw_xy')==next(x['raw_c']for x in witness if x['seed']==s)
        else:
            result['raw_xy']=None
        checks.append(dict(row=n,seed=s,name=row.get('name'),mode=k,matched=all(x is True for x in result.values()),fields=result))
    return checks

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--witness',type=Path)
    ap.add_argument('--runs',type=Path,nargs='+')
    args=ap.parse_args()
    index=reconstruct()
    if not (args.witness or args.runs):
        return index
    result=dict(schema='P470-receipts-v1',witness=None,runs=[])
    if args.witness:
        raw=args.witness.read_bytes()
        result['witness_sha256']=sha(raw)
        result['witness']=check_witness(json.loads(raw),index)
    for f in args.runs or []:
        raw=f.read_bytes().strip()
        r=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
        checks=inspect(r['runs'],index,result['witness'])
        models=Counter((x['seed'],x['name'],x['mode']) for x in checks)
        edition=r.get('source',r.get('book'))
        stage=r.get('stage',r.get('phase'))
        edition_equal=(edition==index['book']) if edition else None
        result['runs'].append(dict(receipt=sha(raw),schema=r.get('schema'),stage=stage,
                                   observed_source_matches=edition_equal,observations=len(checks),
                                   distinct_trial_keys=len(models),matched=sum(x['matched']for x in checks),
                                   checks=checks))
    return result
if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
