"""Retrospective feasibility over the same candidate intervals; this is not prediction."""
from evaluate import *
from itertools import combinations

def projected(t,edges):
    def size(i):return len(t[:i].encode('utf-16-le'))//2
    return [(size(a.left),size(a.right)-size(a.left),*values) for a,values,k,undated in edges]
def can(gold,edges,dims):
    # Must select an ordered non-overlapping subsequence. Track smallest ending position.
    end=0
    for answer in gold:
        options=[v[0]+v[1] for v in edges if v[0]>=end and v[dims]==answer[dims]]
        if not options:return False
        end=min(options)
    return True
def oracle(folder,ranks,report):
    z=json.loads(ranks.read_bytes())
    ref=json.loads(report.read_bytes())
    guard(sha(enc(z['output']))==z['decisions']==ref['decisions'] and ref['profile']==z['profile']==profile())
    metrics={}
    for lang,batch in z['output'].items():
        counts=Counter()
        for s,row in zip(raw(lang,folder),batch,strict=True):
            text=s['Input']
            when=s['Context']['ReferenceDateTime']
            e=candidates(lang,text,when)
            ids=dp(len(text),e)
            pred=projected(text,[e[i] for i in ids])
            guard(list(map(list,pred))==row['loop'])
            every=projected(text,e)
            overlaps=sum(a[0].right>b[0].left and b[0].right>a[0].left for a,b in combinations(e,2))
            gold=[tuple(answer(t)) for t in s['Results']]
            exact=gold==pred
            geo=can(gold,every,slice(2))
            vals=can(gold,every,slice(2,None))
            both=can(gold,every,slice(None))
            guard((not exact or both) and (not both or (geo and vals)))
            counts.update(n=1,with_overlap=int(overlaps>0),overlapping_pairs=overlaps,empty_gold=int(not gold),no_edge=int(not e),
                          missing_span=int(not geo),wrong_value_for_span=int(geo and not both),
                          possible_by_value=int(vals),possible_both=int(both),possible_positive=int(both and bool(gold)),
                          wrong_selection=int(both and not exact),correct=int(exact))
        guard(counts['correct']==ref['report'][lang]['groups']['all']['loop']['full'])
        guard(counts['n']==sum(counts[k] for k in ('correct','wrong_selection','wrong_value_for_span','missing_span')))
        metrics[lang]=counts
    return dict(decisions=z['decisions'],script=sha(Path(__file__).read_bytes()),bounds=metrics)
if __name__=='__main__':print(json.dumps(oracle(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
