"""Materialize the equally informed dictionary controls and run the same parser."""
from pathlib import Path
from collections import Counter
import json,sys,statistics,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cell import parse,need,TYPES
from fixture import ENTITIES,FACTS,PLAN
from evaluate import direct_index,direct,prompts,expected
from journal import replay
from grammar import PATTERNS


class Lookup:
    def __init__(self):
        self.index=direct_index()
        self.rows={}
        for r,i,j in FACTS:
            self.rows.setdefault((r,i),set()).add(j)

    def update(self,step):
        _,op,r,i,prior,j=step
        s=self.rows.setdefault((r,i),set())
        need(tuple(sorted(s))==prior,'table state')
        if op=='replace':
            s.clear()
        if op=='revoke':
            s.remove(j)
        else:
            s.add(j)

    def ask(self,text):
        item=parse(text)
        if item is None:
            return {'status':'unparsed','answer':None}
        lang,path,alias=item
        hits=self.index.get(alias,())
        if not hits:
            return expected('unknown_alias',None,lang)
        if len(hits)>1:
            return expected('ambiguous_alias',None,lang)
        entity=next(iter(hits))
        for r in path:
            if ENTITIES[entity][0]!=TYPES[r]:
                return expected('wrong_type',None,lang)
            row=self.rows.get((r,entity),())
            if not row:
                return expected('unknown_fact',None,lang)
            if len(row)>1:
                return expected('conflict',None,lang)
            entity=next(iter(row))
        return expected('ok',entity,lang)


def bench(question_set,arms):
    """Single process and interpreter. No end-to-end service or build timing."""
    data={name:[] for name in arms}
    items=list(arms.items())
    for rep in range(4):
        for name,op in items[rep%len(items):]+items[:rep%len(items)]:
            start=time.perf_counter_ns()
            for text in question_set:
                op(text)
            elapsed=time.perf_counter_ns()-start
            if rep:
                data[name].append(elapsed/len(question_set)/1000.)
    return {k:dict(us_per_question=v,median=statistics.median(v)) for k,v in data.items()}


def compare(directory):
    records=prompts()
    known=[x[3] for x in records]
    controls=[form.format(alias) for variants in PATTERNS.values()
              for pair in variants.values() for form in pair
              for alias in ('NoSuchUnit','Hexagon','Blue','蓝组')]
    table=Lookup()
    static=Lookup()
    weak=[static.ask(t) for t in known]
    rows=[]
    clock={}
    stored=json.loads((directory/'RESULTS.json').read_bytes())
    activity={}
    for version,step in enumerate([None,*PLAN]):
        if step:
            table.update(step)
        model=replay(directory,version)
        # The same 576 queries use both live readers without memoization.
        direct_out=[table.ask(t) for t in known]
        actual=[model.ask(t) for t in known]
        need(actual==direct_out,'equal treatment')
        mismatch=sum(a!=b for a,b in zip(actual,weak,strict=True))
        need(mismatch==stored['versions'][version]['frozen_mismatches'],'static errors')
        for text in controls:
            need(model.ask(text)==table.ask(text)==static.ask(text),'rejection parity')
        status=Counter(a['status'] for a in actual)
        rows.append(dict(version=version,count=len(known),live_matches=len(actual),
                    static_matches=len(actual)-mismatch,rejection_controls=len(controls),
                    events=dict(status)))
        for (i,path,lang,_,alias),val in zip(records,actual,strict=True):
            same=lang==('en' if alias.isascii() else 'zh')
            tag=('same' if same else 'mixed')+str(len(path))
            c=activity.setdefault(tag,dict(count=0,ok=0))
            c['count']+=1
            c['ok']+=int(val['status']=='ok')
        if version==4:
            # Use all languages and paths. All three methods parse identical prompts.
            cache={}
            clock=bench(known,dict(direct=table.ask,weights=model.ask,
                                   cached=lambda q:model.ask(q,cache)))
        print('checked',version,flush=True)
    return dict(versions=rows,activity=activity,version4_timing=clock,
        changed=sum(x['count']-x['static_matches'] for x in rows),
        agreement=sum(x['live_matches'] for x in rows),parser_controls=len(controls)*len(rows))


if __name__=='__main__':
    root=Path(sys.argv[1])
    result=compare(root)
    with (root/'DIRECT.json').open('x') as out:
        json.dump(result,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(result['version4_timing']))
