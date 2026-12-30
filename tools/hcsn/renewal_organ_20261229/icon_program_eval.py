"""Post-freeze reference comparison. No Qt, devices, services or real user text."""
import json
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import icon_program as model
import icon_program_ref as ref
import hia_q38 as h

HERE=Path(__file__).resolve().parent


def check(ok,msg):
    if not ok:
        raise AssertionError(msg)


def baselines(s,focus,lang,book):
    target=ref.LABELS[lang]
    pieces=s.translate(str.maketrans('（，）(,)','      ')).split()
    order=[target.index(w) for w in pieces if w in target]
    copy=[target.index(w) for i,w in enumerate(pieces)
          if w in target and (not i or pieces[i-1]!=ref.TERMS[lang]['case'])]
    flat=copy[:]
    for i,w in enumerate(pieces):
        if w==ref.TERMS[lang]['flip']:
            flat=flat[::-1]
        if w==ref.TERMS[lang]['copies']:
            flat*=2 if pieces[i+1] in ('2','二') else 3
    lookup=book.get((s,focus),[])
    return dict(word_order=order,copy_arguments=copy,flat_unary=flat,
                literal_table=lookup,table_then_copy=lookup or copy)


class Ablation:
    """Substitute only the marked signal; keep numerical operations native."""
    def __init__(self,e,kind):
        self.e=e
        self.kind=kind
        self.used=0
        self.identities={id(v):model._wire(range(n)) for (op,n),v in model.ROUTES.items()
                         if op=='reverse'}
    def step(self,x,rows,r):
        if self.kind=='always_true' and rows is model.GATE:
            x=x[:20]+(1,0)+x[22:]
            self.used+=1
        if self.kind=='no_reverse' and id(rows) in self.identities:
            rows=self.identities[id(rows)]
            self.used+=1
        return self.e.step(x,rows,r)


def kernel(engine):
    counts=Counter()
    for lang in (0,1):
        for i in ref.ID:
            ans=model._literal(engine,ref.LABELS[lang][i])
            check(ans==(i,)+(0,)*9,'literal')
            counts['literal']+=1
    for q in ref.ID:
        for s in ref.ID:
            flags=model._flags(engine,q,s)
            check(flags==(int(q==s),int(q!=s)),'branch comparator')
            counts['flags']+=1
            for a in range(8):
                for b in range(8):
                    left=tuple((a+i)%8 for i in range(10))
                    right=tuple((b+3*i)%8 for i in range(10))
                    result=model._choose(engine,flags,left,right)
                    check(result==(left if q==s else right),'branch routing')
                    counts['branch_vectors']+=1
    for (op,n),matrix in model.ROUTES.items():
        for active in range(20):
            x=tuple(7*int(i==active) for i in range(20))
            y,r=model._layer(engine,x,matrix)
            a=x[:n]
            want=a[::-1] if op=='reverse' else a+x[10:20-n] if op=='seq' else a*int(op[-1])
            check(y==want+(0,)*(20-len(want)) and not any(r),'basis route')
            counts['routing_basis']+=1
    return dict(counts)


def main():
    frozen=json.loads((HERE/'icon_program_freeze.json').read_text())
    check(model.PIN==frozen['weights'] and ref.SEED==frozen['seed'],'weight pin')
    for module in (model,ref,h):
        p=Path(module.__file__)
        check(sha256(p.read_bytes()).hexdigest()==frozen['pins'][p.name],'source pin')
    e=h.CarryNative()
    book=ref.primitive_book()
    check(len(book)==5880,'shallow lookup size')
    digest=sha256()
    counts=defaultdict(Counter)
    misses=[]
    empirical=defaultdict(set)
    probes=0
    conditional_switches=0
    no_rev=Ablation(e,'no_reverse')
    always=Ablation(e,'always_true')

    def score(t,lang,focus,group,*details):
        nonlocal probes
        text=ref.render(t,lang)
        truth=ref.interpret(t,focus)
        check(truth and len(truth)<=10,'valid answer bound')
        results=baselines(text,focus,lang,book)
        if group!='short':
            check(not results['literal_table'],'lookup contamination')
        output=model.propose(text,focus,e)
        results['hia']=output
        if 'four_ops' in details:
            results['no_reverse']=model.propose(text,focus,no_rev)
            results['always_true']=model.propose(text,focus,always)
        if output!=truth and len(misses)<5:
            misses.append([text,focus,truth,output])
        for key in (group,*details):
            counts[key]['n']+=1
            for method,y in results.items():
                if method in ('no_reverse','always_true') and key!='four_ops':
                    continue
                counts[key][method]+=int(y==truth)
        digest.update(json.dumps([group,text,focus,truth,results],sort_keys=True,ensure_ascii=False,
                                 separators=(',',':')).encode())
        probes+=1
        return output,truth

    for i,t in enumerate(ref.shallow()):
        for lang in (0,1):
            score(t,lang,i%7+1,'short')
    held=list(ref.unseen())
    check(len({t for _,t in held})==210,'unique held-out trees')
    for stratum,t in held:
        for lang in (0,1):
            expected=[]
            actual=[]
            for focus in ref.ID:
                got,want=score(t,lang,focus,'compositions',stratum,('English','Chinese')[lang])
                expected.append(tuple(want))
                actual.append(tuple(got))
                empirical[stratum].add((len(want),len(got)))
            if len(set(expected))>1:
                counts['observable_branches']['language_programs']+=1
                counts['observable_branches']['exact_all_7_focus']+=int(expected==actual)
                conditional_switches+=sum(int(a!=b) for j,a in enumerate(expected) for b in expected[:j])
    for left,right in ref.scope_pairs():
        for lang in (0,1):
            l=ref.render(left,lang)
            r=ref.render(right,lang)
            check(baselines(l,1,lang,book)==baselines(r,1,lang,book),'shortcut differs inside pair')
            x,a=score(left,lang,1,'scope')
            y,b=score(right,lang,1,'scope')
            check(a!=b,'scope pair not distinguishable')
            counts['scope_pairs']['pairs']+=1
            counts['scope_pairs']['both_correct']+=int(x==a and y==b)
    for key,n in frozen['expected_cases'].items():
        check(counts[key]['n']==n,'case count')
    counts['observable_branches']['unequal_focus_pairs']=conditional_switches
    invalid_before=e.calls
    for text,s in ref.invalid():
        ans=model.propose(text,s,e)
        counts['invalid']['n']+=1
        counts['invalid']['refused']+=int(ans==[])
        if ans and len(misses)<5:
            misses.append([text,s,[],ans])
    counts['invalid']['native_calls']=e.calls-invalid_before
    for s,k,want in (('repeat(2,seq(play,repeat(2,seq(next,previous))))',None,[1,7,6,7,6]*2),
                     (' 若选中 (播放, 重复(3, 加), 停止) ',1,[4]*3),
                     ('reverse(reverse(reverse(reverse(pause))))',None,[2]),
                     ('seq(if_selected(play,stop,repeat(3,minus)),plus)',1,[3,4])):
        counts['valid_boundaries']['n']+=1
        counts['valid_boundaries']['correct']+=int(model.propose(s,k,e)==want)
    numeric=kernel(e)
    asm=h.CarryAssembly()
    sample=[(ref.render(held[0][1],0),1),(ref.render(held[0][1],1),7),
            ('seq(reverse(seq(previous,play)),pause)',None)]
    for text,k in sample:
        check(model.propose(text,k,asm)==model.propose(text,k,e),'assembly parity')
    example='seq(next,if_selected(next,play,pause))'
    counter=dict(expression=example,start=1,static_result=model.propose(example,1,e),
                 hypothetical_focus_follows_click=[7,1])
    result=dict(backend=e.backend,native_calls_including_controls=e.calls,asm_cases=len(sample),
                asm_calls=asm.calls,pins=frozen['pins'],weights=model.PIN,seed=ref.SEED,
                runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                cases_digest=digest.hexdigest(),positive_probes=probes,lookup_entries=len(book),
                ablation_edits=dict(no_reverse=no_rev.used,always_true=always.used),
                metrics={k:dict(v) for k,v in counts.items()},numerical=numeric,
                lengths={k:sorted(v) for k,v in empirical.items()},errors=misses,
                counterexample=counter)
    print(json.dumps(result,indent=2,sort_keys=True,ensure_ascii=False))


if __name__=='__main__':
    main()
