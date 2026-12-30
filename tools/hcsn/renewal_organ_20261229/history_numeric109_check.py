"""Integrity of the overlapping 109-item review. Raw cache check optional."""
from pathlib import Path
from collections import Counter
from hashlib import sha1
import argparse,json
def verify(condition):
    if not condition:raise ValueError('numeric109 consistency')
def main(root,ledger,cache):
    def get(name):return json.loads((root/name).read_bytes())
    idx=get('history_numeric109.json')
    items={int(k):(b,n) for k,(b,n) in idx['payload_rank_to_git_oid_and_bytes'].items()}
    prior=set(get('index101.json')['payloads'].values())
    A=idx['priority_objects']
    B=idx['matched_paths']
    G=idx['grammar']
    verify(len(items)==len({b for b,n in items.values()})==idx['objects']==109)
    verify(sum(n for b,n in items.values())==idx['bytes']==23922561)
    verify(len(prior)==101 and not prior&{b for b,n in items.values()})
    verify(set(A+B+G)==set(items) and len(A)==9 and len(G)==7 and len(B)==99 and len(set(B))==97)
    verify(Counter(B)-Counter(set(B))==Counter([2127,2144]))
    verify(set(A)&set(B)=={2127,2128,2509,2511} and not set(G)&set(A+B))
    if ledger:
        keep={i:b for line in ledger.open('rb') for b,c,k,i,s,p,t in [json.loads(line)] if s=='unverified' and k=='P'}
        verify(all(keep[i]==b for i,(b,n) in items.items()))
    if cache:
        for b,n in items.values():
            p=cache/b
            verify(not p.is_symlink() and p.is_file() and p.stat().st_size==n)
            verify(sha1(b'blob %d\0'%n+p.read_bytes()).hexdigest()==b)
    study=get('history_matched.json')
    verify(study['objects']==97 and study['paths']==99 and study['bytes_by_path']==sum(items[i][1] for i in B))
    verify(len(study['clock']['byCandidate'])==9 and study['clock']['scalar_predictions']==55296)
    verify(all(sum(q['correct'] for q in rows['rows'])==rows['hits'] for rows in study['crema'].values()))
    ref={x['seed']:x['correct'] for x in study['crema']['keep_16']['rows']}
    verify(all(q['correct']-ref[q['seed']]==q['gained']-q['lost'] for rows in study['crema'].values() for q in rows['rows']))
    base=get('priority_controls.json')
    verify(base['stored_bytes']==sum(items[i][1] for i in A))
    verify(abs(study['clock']['max_abs_prediction_difference'])<1e-4)
    for prefix,i in [('forward_16','2511'),('forward_128','2509')]:
        row=next(x for x in study['crema'][prefix]['rows'] if x['seed']==137)
        verify(row['correct']==base['crema'][i]['correct'] and abs(row['nll']-base['crema'][i]['nll'])<1e-11)
    factor=get('grammar_factor.json')
    u=factor['delta']
    verify(u['packed_bytes']==833*2+u['nonzero_bit_patterns']*5==32141)
    verify(u['dense_bytes']==13*64*256*4)
    for t in factor['three_sizes'].values():
        verify(t['factor_rank']==64 and t['extra_bytes_with_dense']-t['extra_bytes_with_pack']==u['dense_bytes']-u['packed_bytes'])
        v=t['heldout']
        verify(v['positive_book_sum']+v['negative_book_sum']==v['net_hits'])
        verify(v['more_hits']+v['same_hits']+v['fewer_hits']==v['nll_lower']==21)
    print(json.dumps({'objects':len(items),'bytes':sum(n for b,n in items.values()),'prior101_overlap':0,
        'ledger_checked':bool(ledger),'raw_cache_rechecked':bool(cache),'matched_paths':len(B),'matched_objects':len(set(B))}))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('--ledger',type=Path)
    p.add_argument('--cache',type=Path)
    a=p.parse_args()
    main(a.root,a.ledger,a.cache)
