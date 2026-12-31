"""Descriptive, post-score diagnostics on existing readouts. No model selection."""
from pathlib import Path
from collections import defaultdict,Counter
from decimal import Decimal
from fractions import Fraction
import json,sys
from score import judge,counts,numeric,sha,sha1,pack,HERE


def describe(folder,stream):
    sealed=json.loads((HERE/'SEALED.json').read_bytes())
    official=json.loads((HERE/'SCORED.json').read_bytes())
    data=stream.read_bytes()
    assert sha(data)==sealed['sealed']==official['new_stream']
    payload=json.loads(data)['arms']
    buf=(folder/'aggregate.json').read_bytes()
    assert len(buf)==598951 and sha1(b'blob 598951\0'+buf).hexdigest()=='23ee9f8525a080a010174a06f421c2da8f3160bd'
    rows=json.loads(buf)
    assert sha(pack([row['sQuestion'] for row in rows]))==sealed['input']
    labels=[numeric(row['lSolutions']) for row in rows]
    raw=[Fraction(Decimal(str(row['lSolutions'][0]))) for row in json.loads(buf,parse_float=Decimal)]
    typed=Counter()
    groups=defaultdict(list)
    held=Counter()
    effects=Counter()
    programs=Counter()
    interpreted=[('finite',payload['main']['events']),('relaxed',payload['main']['alternatives']['unrestricted'])]
    for mode,answers in interpreted:
        for i,v in enumerate(answers):
            guess=v[0] if mode=='finite' else v
            if guess is None:continue
            typed[mode+'.answered']+=1
            current=judge(guess,labels[i],True)
            strict=judge(guess,labels[i],False)
            for tolerance in (False,True):
                changed=judge(guess,raw[i],tolerance)!=judge(guess,labels[i],tolerance)
                if changed:typed[mode+('.tolerance' if tolerance else '.strict')+'_raw_change']+=1
            if strict!=current:
                delta=abs(Fraction(guess)-labels[i])
                assert 0<delta<=Fraction(1,10**6)
                tag='le_1e-12' if delta<=Fraction(1,10**12) else 'le_1e-9' if delta<=Fraction(1,10**9) else 'le_1e-6'
                held[mode+'.'+tag]+=1
    for arm,record in payload.items():
        for k,reason in record['receipts']:
            if k>1:programs[arm+'.'+str(k)+'.'+reason]+=1
    primary=payload['main']
    for i,(value,name,commands) in enumerate(primary['events']):
        n,reason=primary['receipts'][i]
        if n>1:
            state=judge(value,labels[i],True)
            assert payload['single']['events'][i][0] is None
            groups['role.'+name].append(state)
            groups['program.'+'.'.join(e[2] for e in commands)].append(state)
        if reason not in ('whole_required','remainder'):continue
        value=primary['alternatives']['unrestricted'][i]
        assert value is not None and primary['alternatives']['rational'][i] is None
        row,col,op=commands[-1]
        category='row'+str(row)+'.'+op+'.'+reason
        d=Fraction(value).denominator
        assert d!=1
        for p in (2,5):
            while d%p==0:d//=p
        nature='repeating' if d>1 else 'finite'
        effects[category+'.'+nature]+=1
        groups[category+'.tolerant'].append(judge(value,labels[i],True))
        groups[category+'.strict'].append(judge(value,labels[i],False))
    return dict(sealed=sealed['sealed'],program_lengths=programs,decimal_comparison=dict(
        raw_label_lexeme_differences=sum(a!=b for a,b in zip(labels,raw,strict=True)),
        parsed_vs_lexical=typed,accepted_only_at_tolerance=held),blocked_values=effects,
        descriptive={k:counts(v) for k,v in groups.items()})


if __name__=='__main__':
    if not __debug__:raise RuntimeError("checks required")
    print(json.dumps(describe(*(Path(v) for v in sys.argv[1:])),sort_keys=True,indent=1))
