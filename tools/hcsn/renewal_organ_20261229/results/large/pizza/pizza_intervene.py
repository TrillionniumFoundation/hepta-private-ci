"""Post-hoc controlled intervention on generated examples only; no official test access."""
from pathlib import Path
import sys,copy,json,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_synth as s


def scope_count(nodes,lex):
    x=[s.flush(t,False)for t in nodes]
    y=[s.flush(t,True)for t in nodes]
    out=s.model.batch(x,s.model.weights(),lex)
    return [a==b for a,b in zip(out,y,strict=True)]


def effect(nodes):
    # Two-way transfer of the only feature under examination, on in-memory copies.
    l0=s.model.lexicon()
    l1=s.model.lexicon(learned=True)
    token=('the',)
    s.need(token not in l0 and s.model.route(l1[token])==s.base.NEG,'article status')
    remove=dict(l1)
    remove.pop(token)
    add=dict(l0)
    add[token]=l1[token]
    lexical=dict(parent=l0,edited=l1,revert_one=remove,insert_one=add)
    stripped=copy.deepcopy(nodes)
    for top in stripped:
        s.need(top[-1]=='for the table','synthetic suffix')
        top[-1]='for pickup'
    def summary(scans):
        counts={k:sum(v)for k,v in scans.items()}
        for left,right in [('revert_one','edited'),('insert_one','parent'),('revert_one','parent')]:
            pairs=list(zip(scans[left],scans[right],strict=True))
            counts[left+'/'+right]=dict(repair=sum(x and not y for x,y in pairs),loss=sum(y and not x for x,y in pairs))
        return counts
    return dict(n=len(nodes),original=summary({k:scope_count(nodes,v)for k,v in lexical.items()}),
              neutral_tail=summary({k:scope_count(stripped,v)for k,v in lexical.items()}))


if __name__=='__main__':
    s.need(not (ROOT/'corpus/data/PIZZA_test.json').exists(),'test isolation')
    s.need(hashlib.sha256((ROOT/'pizza_synth_result.json').read_bytes()).hexdigest()=='43aaaaf08b8cf4b467d6696ef75efbb72d5cb0602b0cdda1b100e9f5854b91f2','anchor')
    _,_,groups=s.groups()
    result={k:effect(groups[k])for k in ('recombine','reverse_items','wide')}
    b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    out=ROOT/'pizza_intervene.json'
    if '--check'in sys.argv:s.need(b==out.read_bytes(),'replay')
    else:
        with out.open('xb')as f:f.write(b)
    print(result['recombine'],result['wide'],hashlib.sha256(b).hexdigest(),flush=True)
