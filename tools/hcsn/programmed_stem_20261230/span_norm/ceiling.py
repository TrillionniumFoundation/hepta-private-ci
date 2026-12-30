"""Post-hoc decomposition of frozen predictions. Oracles are never used as model inputs."""
from matrix import *

def address(data,frames,panels):
    records=[e for a in data for p in a['paragraphs'] for e in p['qas']]
    base=Counter()
    parts=defaultdict(Counter)
    overlap=defaultdict(Counter)
    spans_norm={}
    for e,(pi,task,coords) in zip(records,frames,strict=True):
        _,text,spans=panels[pi]
        refs={norm(item['text']) for item in e['answers']}
        gold={(a['answer_start'],a['answer_start']+len(a['text'])) for a in e['answers']}
        if pi not in spans_norm:
            spans_norm[pi]={z:norm(text[z[0]:z[1]]) for z in spans}
        labels=spans_norm[pi]
        coord=coords[ARMS.index(MAIN)]
        same={k:v for k,v in zip(ARMS,coords,strict=True) if k.endswith('_boost_4.6')}
        exact_sites=[z for z in coords if z in labels and labels[z] in refs]
        absent=not (gold & spans)
        no_alias=not any(v in refs for v in labels.values())
        reject=coord==(-1,-1)
        require(reject==all(z==(-1,-1) for z in coords))
        if coord in gold:position='hit'
        elif absent:position='missing'
        elif reject:position='reject'
        else:position='rank'
        if coord in exact_sites:bucket='hit'
        elif no_alias:bucket='missing'
        elif reject:bucket='reject'
        elif exact_sites:bucket='rank_with_alternative'
        else:bucket='rank_no_alternative'
        for dst in (base,parts[task]):
            dst['n']+=1
            dst['position_'+position]+=1
            dst['normalized_'+bucket]+=1
            dst['all_agree']+=len(set(coords))==1 and not reject
            dst['all_agree_wrong']+=len(set(coords))==1 and not reject and coord not in exact_sites
            dst['six_agree']+=len(set(same.values()))==1 and not reject
            dst['six_agree_wrong']+=len(set(same.values()))==1 and not reject and coord not in exact_sites
            dst['main_singleton']+=coord in exact_sites and len(exact_sites)==1
            dst['answerable_after_rejection']+=reject and not no_alias
        overlap[position][bucket]+=1
    require(sum(v for k,v in base.items() if k.startswith('normalized_'))==base['n'])
    require(sum(v for k,v in base.items() if k.startswith('position_'))==base['n'])
    return dict(overall=base,by_type=parts,position_to_normalized=overlap)

def replay(squad,aqa):
    require(locked()=='cfe505e637d0292464ba671d910ae9f8869b48cf98f9f5ad8ae0793c6dc3482f')
    b=(HERE/'RESULTS.json').read_bytes()
    require(sha(b)=='9856268c4f11e195bb9c2ed0edf792ec787011bfcb4b13c17c6e9c2060f8b6d8')
    official=json.loads(b)['splits']
    res={}
    for s,raw in load_inputs(squad,aqa).items():
        data=json.loads(raw)['data']
        out,panels,_=infer(data)
        require(sha(pack(out))==official[s]['predictions'])
        measures=address(data,out,panels)
        c=measures['overall']
        ref=official[s]['metrics'][MAIN]
        require(c['normalized_hit']==ref['exact'] and c['position_hit']==ref['position'])
        require(c['position_missing']+official[s]['totals']['candidate_position']==c['n'])
        res[s]=measures
    return res
if __name__=='__main__':
    print(json.dumps(replay(*acquire()),sort_keys=True,indent=1))
