"""In-memory structural test. No account, real dialogue or service access."""
import json
from hashlib import sha256
from pathlib import Path
from collections import Counter,defaultdict
import woz_reply as gen
import woz_reply_parse as inv
import woz_reply_ref as ref
from woz_reply_book import check,key,verify

CLAIMS=('booked','confirmed','cancelled','canceled','submitted','succeeded','reserved',
        '预订成功','已预订','已确认','已取消','已提交','成功预订')


class Perturbed:
    def __init__(self,base,mode):
        self.base=base
        self.mode=mode
        self.calls=0

    def step(self,x,w,r):
        if self.mode=='equal' and w is gen.CMP:
            x=x[:8]*2+x[16:24]*2
            self.calls+=1
        if self.mode=='rotate_service' and w is gen.TARGET:
            x=x[:3]+(x[5],x[3],x[4])+x[6:]
            self.calls+=1
        return self.base.step(x,w,r)


def refusals(e):
    stats=Counter()
    for k,vals in ref.VALID.items():
        d=k.split('-')[0]
        for x in (None,'',0,1,True,False,[],{},'unknown','0','18',' 1','1 ','01','25:00',
                  '12:60','Monday','tomorrow','booked','monday\n','周一'):
            if x in vals:
                continue
            for args in (({k:x},{},'confirm'),({},{k:x},'correct')):
                a,b,action=args
                stats['invalid_field']+=1
                stats['invalid_field_rejected']+=int(gen.reply(a,d,action,previous=b,engine=e) is None)
    for v in ('11','12','13','14'):
        stats['invalid_field']+=1
        stats['invalid_field_rejected']+=int(gen.reply({'train-bookpeople':v},'train','confirm',engine=e) is None)
    for args in [({},'hotel','correct','en'),({'train-bogus':'7'},'train','ask','zh'),
                 (None,'hotel','ask','zh'),('','train','ask','en'),({},'bus','ask','zh'),
                 ({},'hotel','book','en'),({},'restaurant','ask','de'),({},1,'ask','zh'),
                 ({},'train',['ask'],'en'),({},'train','confirm',False)]:
        stats['invalid_control']+=1
        stats['invalid_control_rejected']+=int(gen.reply(*args,engine=e) is None)
    for t in (None,'','Booking confirmed.','火车出行草稿已经预订成功。','For the train draft, could you provide the dining day?',
              'For the restaurant draft, could you provide the dining day and the dining day?',
              'For the restaurant draft, could you provide the dining time and the dining day?',
              'Does the hotel draft look right with 1 guests?',
              'Does the train draft look right with 11 passengers?',
              'Does the restaurant draft look right with 24:00 as the dining time?',
              '酒店入住草稿中，入住人数为10人。请核对这些信息。','火车出行草稿中，入住日为周一。请核对这些信息。',
              '餐厅预订草稿中，用餐时间为14:50。请核对这些信息。已提交。',
              '火车出行草稿还缺乘客人数、出发日，能补充一下吗？',
              '与上一份酒店入住草稿相比，入住时长不再列出（3晚）。',
              'Compared with the previous hotel draft, the number of guests is no longer listed. Booked.'):
        stats['bad_surface']+=1
        stats['bad_surface_rejected']+=int(inv.parse(t) is None)
    return dict(stats)


def check_rails(e):
    # All representable current codes with lower/equal/higher and edge priors.
    pairs=[(i,j) for i in range(1441) for j in sorted({0,max(0,i-1),i,min(1440,i+1),1440})]
    for start in range(0,len(pairs),8):
        part=pairs[start:start+8]
        a,b=zip(*(part+[(0,0)]*(8-len(part))))
        cmp,_=gen._step(e,gen.CMP,a+b+tuple(2047-x for x in a+b),gen.CMP_R)
        present,_=gen._step(e,gen.PRES,a+b,gen.PRES_R)
        check(cmp[:16]==tuple(int(x>=y) for x,y in zip(a+b,b+a)),'comparison')
        check(present[:16]==tuple(int(x>0) for x in a+b),'presence')
    return len(pairs)


def main():
    frozen=verify()
    e=gen.h.CarryNative()
    eq=Perturbed(e,'equal')
    shift=Perturbed(e,'rotate_service')
    digest=sha256()
    stats=defaultdict(Counter)
    labels=Counter()
    groups=defaultdict(Counter)
    errors=[]
    shots=0
    for d,sample,codes,current,previous in ref.snapshots():
        shots+=1
        foil_cur,foil_old=ref.perturb(d,sample,codes,current,previous)
        for l in ref.LANGS:
            for act in ref.ACTS:
                wanted=ref.expected(current,previous,d,act,l)
                check(wanted==ref.expected(foil_cur,foil_old,d,act,l),'foil changed truth')
                text=gen.reply(current,d,act,l,previous=previous,engine=e)
                foil=gen.reply(foil_cur,d,act,l,previous=foil_old,engine=e)
                msg=inv.parse(text)
                ok=msg==wanted and ((text is None)==(wanted is None))
                n=0 if not wanted else len(wanted['items'])
                if n:
                    labels.update(role for role,value in wanted['items'].values())
                if not ok and len(errors)<4:
                    errors.append((wanted,text,msg))
                label=('abstain','single','multi','multi')[n]
                claim=int(any(x in (text or '').lower() for x in CLAIMS))
                for name in ('all',act,l,d,label):
                    out=stats[name]
                    out['n']+=1
                    out['exact']+=int(ok)
                    out['invariant']+=int(text==foil)
                    out['claim_markers']+=claim
                if act=='correct':
                    groups[(d,l,sample,key(current))][key(wanted)]+=1
                    if sample==0 and l=='en':
                        row=stats['correct_ablation']
                        row['n']+=1
                        for name,core in [('same_comparator',eq),('other_service',shift)]:
                            wrong=gen.reply(foil_cur,d,act,l,previous=foil_old,engine=core)
                            row[name+'_exact']+=int(inv.parse(wrong)==wanted)
                # A direct field display supplies values, without historical
                # labels. Compare only the set of current key/value literals.
                if wanted:
                    facts={k:v for k,(_,v) in wanted['items'].items() if v is not None}
                    raw=stats['literal_sets_'+act]
                    raw['outputs']+=1
                    raw['same_current_pairs']+=int(facts==current)
                    raw['extra_display_pairs']+=len(current.keys()-facts.keys())
                    raw['required_pairs']+=len(facts)
                    raw['required_pairs_visible']+=sum(current.get(k)==v for k,v in facts.items())
                digest.update(key([d,l,act,codes,current,previous,wanted,text,foil]).encode())
    check(shots==frozen['snapshots'] and stats['all']['n']==frozen['trials']==frozen['perturbations'],
          'trial count')
    cap=sum(max(g.values()) for g in groups.values())
    check(all(max(g.values())==1 for g in groups.values()),'same current histories')
    stats['current_only_correct']=dict(groups=len(groups),max_exact=cap,trials=stats['correct']['n'])
    probes=check_rails(e)
    invalid=refusals(e)
    asm=gen.h.CarryAssembly()
    seq={'restaurant-bookpeople':'1','restaurant-booktime':'23:59','train-day':'friday'}
    before={'restaurant-bookday':'monday','restaurant-booktime':'00:00','hotel-bookstay':'5'}
    examples={}
    for act in ref.ACTS:
        for lang in ref.LANGS:
            native=gen.reply(seq,'restaurant',act,lang,previous=before,engine=e)
            cross=gen.reply(seq,'restaurant',act,lang,previous=before,engine=asm)
            check(native==cross,'source/native parity')
            examples[act+'_'+lang]=native
    # A syntax-only decoder cannot establish support. Both outputs below
    # are valid independently, yet interchanging them yields a false claim.
    x=gen.reply({'train-bookpeople':'1'},'train','confirm','en',engine=e)
    y=gen.reply({'train-bookpeople':'2'},'train','confirm','en',engine=e)
    check(inv.parse(x) is not None and inv.parse(y) is not None and inv.parse(x)!=inv.parse(y),'witness')
    dropped=gen.reply({'train-day':'monday'},'hotel','correct','zh',
                      previous={'hotel-bookpeople':'2'},engine=e)
    print(json.dumps(dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                        cases_sha256=digest.hexdigest(),weights=gen.PIN,
                        backend=e.backend,native_calls_including_controls=e.calls,assembly_calls=asm.calls,
                        assembly_cases=6,rail_pairs=probes,transition_patterns=shots,
                        metrics={k:dict(v) for k,v in stats.items()},events=dict(labels),invalid=invalid,
                        examples=examples,unsupported_substitution=[x,y],filtered_snapshot=dropped,
                        errors=errors),indent=2,sort_keys=True,ensure_ascii=False))


if __name__=='__main__':
    main()
