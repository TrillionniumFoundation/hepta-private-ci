"""Finite-population controlled-response bounds from six pair tables, without item rows."""
from itertools import product
import json,sys
from exit_cross import CELLS,EDGES
from counter import HERE,encode,sha


def sign(pattern):
    a,b,c,d=pattern
    value=a-b-c+d
    return int(value>0)-int(value<0)


def pattern(mask):
    return tuple((mask>>i)&1 for i in range(4))


def counts(item,metric):
    # Singletons and pair intersections are fixed. Choose disjoint counts of
    # the four triple-only types and the all-four type before filling pairs.
    n=item['n']
    one=[item['totals'][k][metric] for k in CELLS]
    pairs={ (1<<CELLS.index(x))+(1<<CELLS.index(y)):item['paired'][metric][x+'_'+y]['both']
           for x,y in EDGES}
    assert len(pairs)==6
    triples=[7,11,13,14]
    valid=0
    lower=max(0,sum(one)-3*n,max(v+pairs[15-k]-n for k,v in pairs.items()))
    for all_four in range(lower,min(pairs.values())+1):
        limits=[min(n-one[(15-t).bit_length()-1],
                    min(v for k,v in pairs.items() if k&t==k)-all_four) for t in triples]
        for raw in product(*(range(limit+1) for limit in limits)):
            z=[0]*16
            z[15]=all_four
            for t,v in zip(triples,raw,strict=True):
                z[t]=v
            for k,v in pairs.items():
                z[k]=v-all_four-sum(z[t] for t in triples if t&k==k)
            if min(z)<0:
                continue
            for i,v in enumerate(one):
                mask=1<<i
                z[mask]=v-sum(z[t] for t in range(16) if t&mask and t!=mask)
            z[0]=n-sum(z)
            if min(z)<0:
                continue
            same=pos=neg=0
            for t,v in enumerate(z):
                a,b,c,d=pattern(t)
                if a==c and b==d:
                    same+=v
                s=sign((a,b,c,d))
                pos+=v*(s>0)
                neg+=v*(s<0)
            e=item['effects'][metric]
            if same>=item['same_prefix'] and (pos,neg)==(e['positive'],e['negative']):
                valid+=1
                yield z
    if valid==0:
        raise ValueError('incompatible binary margins')


def events(z):
    # The first bit in a cell name chooses history, the second answer weights.
    # For a gain/loss, classify which single changes already reach the joint value.
    out={}
    for t,v in enumerate(z):
        a,b,c,d=pattern(t)
        h=a!=c or b!=d
        w=a!=b or c!=d
        kind='both_stages' if h and w else 'history_only' if h else 'answer_only' if w else 'constant'
        out[kind]=out.get(kind,0)+v
        if a!=d:
            label='gain' if d else 'loss'
            method='both_sufficient' if b==c==d else 'joint_required' if b==c else 'history' if c==d else 'answer'
            key=label+'_'+method
            out[key]=out.get(key,0)+v
        if a!=b and a==d and b==c:
            out['sign_flip']=out.get('sign_flip',0)+v
        if a==d and (b!=a or c!=a):
            out['offset']=out.get('offset',0)+v
    assert sum(out[k] for k in ('both_stages','history_only','answer_only','constant'))==sum(z)
    return out


def region(item,metric):
    values=[events(v) for v in counts(item,metric)]
    bounds={k:[min(x[k] for x in values),max(x[k] for x in values)] for k in values[0]}
    return dict(tables=len(values),bounds=bounds)


def align(success,digits,same):
    """Match the two binary response histograms up to permutation of identical rows."""
    assert sum(success)==sum(digits)<=10
    slots=[k for k in reversed(range(16)) for _ in range(success[k])]
    left=list(digits)
    def rec(pairs,equal):
        j=len(pairs)
        if j==len(slots):
            if equal>=same:
                yield pairs
            return
        s=slots[j]
        start=pairs[j-1][1] if j and slots[j-1]==s else 0
        for f in range(start,16):
            if not left[f] or (s&f)!=s:
                continue
            left[f]-=1
            eligible=all((v>>2)==(v&3) for v in (s,f))
            yield from rec(pairs+[(s,f)],equal+eligible)
            left[f]+=1
    yield from rec([],0)


def overlaps(item):
    # Here canonical = correct = format = stop in every cell by nested
    # inclusions and equal totals. This guarantees success implies first_digit.
    assert all(len({v[k] for k in ('canonical','correct','format','stop')})==1
               and v['tokens']==2*item['n'] for v in item['totals'].values())
    assert all(item['paired'][k]==item['paired']['correct'] for k in ('canonical','format','stop'))
    results=[]
    for s in counts(item,'correct'):
        for f in counts(item,'first_digit'):
            for matched in align(s,f,item['same_prefix']):
                values={}
                for i,j in [(0,3),(2,3)]:
                    for change,tag in [((0,1),'gain'),((1,0),'loss')]:
                        values[CELLS[i]+'_'+CELLS[j]+'_'+tag]=sum(
                            all((pattern(x)[i],pattern(x)[j])==change for x in pair) for pair in matched)
                results.append(values)
    assert results
    return dict(tables=len(results),bounds={k:[min(v[k] for v in results),max(v[k] for v in results)]
                                            for k in results[0]})


def combine(doc):
    result={}
    groups=doc['groups']
    for metric in ('correct','first_digit','canonical','format','stop'):
        overall=region(groups['all'],metric)
        parts=[region(item,metric) for tag,item in groups.items() if tag!='all']
        refined={k:[sum(v['bounds'][k][i] for v in parts) for i in range(2)] for k in overall['bounds']}
        for k,(a,b) in refined.items():
            low,high=overall['bounds'][k]
            assert low<=a<=b<=high
        result[metric]=dict(pooled=overall,stratified=refined,
                            strata_tables=dict(zip([k for k in groups if k!='all'],[p['tables'] for p in parts],strict=True)))
    return dict(receipt=sha(encode(doc)),statistics=result,
                overlaps={k:overlaps(v) for k,v in groups.items() if k!='all'})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    values=combine(json.loads((HERE/'exit.json').read_bytes()))
    path=HERE/'response.json'
    if '--generate' in sys.argv:
        path.write_text(json.dumps(values,sort_keys=True,indent=2)+'\n')
    assert json.loads(path.read_bytes())==values
    print(json.dumps(values['statistics']['correct'],indent=2))
