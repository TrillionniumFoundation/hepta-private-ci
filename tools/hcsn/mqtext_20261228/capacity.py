"""Post-freeze interface diagnostic. Retain full traces or decline. No truncation."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from .dataset import CF,TEMPORAL,records,check
    from .frontend import Parser
else:
    from dataset import CF,TEMPORAL,records,check
    from frontend import Parser

LIMIT=4


def status(pred):
    if pred is None:
        return 'abstain'
    if len(pred[1])>LIMIT:
        return 'over_limit'
    return 'admit'


def trace_or_none(pred):
    return pred if status(pred)=='admit' else None


class Counts:
    def __init__(self):
        self.cases=0
        self.questions=0
        self.any_long=0
        self.lens=Counter()
        self.per_question=Counter()
        self.first=Counter()
        self.consensus=Counter()
        self.sha=sha256()

    def add(self,queries,parser):
        traces=[parser.parse(q) for q in queries]
        vote=parser.consensus(queries)
        self.cases+=1
        self.questions+=len(queries)
        self.any_long+=any(status(t)=='over_limit' for t in traces)
        self.per_question.update(map(status,traces))
        self.first[status(traces[0])]+=1
        self.consensus[status(vote)]+=1
        self.lens.update(len(t[1]) for t in traces if t is not None)
        admitted=[trace_or_none(t) for t in traces]
        self.sha.update((json.dumps([admitted,trace_or_none(vote)],separators=(',',':'))+'\n').encode())

    def report(self):
        def dump(c,n):
            check(sum(c.values())==n,'capacity audit extent')
            return {key:c[key] for key in ('admit','abstain','over_limit')}
        return dict(cases=self.cases,questions=self.questions,
                    cases_with_overflow=self.any_long,
                    per_question=dump(self.per_question,self.questions),
                    first=dump(self.first,self.cases),
                    consensus=dump(self.consensus,self.cases),
                    raw_depths=dict(self.lens),accepted_trace_sha256=self.sha.hexdigest())


def audit(folder):
    parser=Parser.from_folder(folder)
    stats={'CF_dev':Counts(),'CF_unseen':Counts(),'T_all':Counts()}
    for name in (CF,TEMPORAL):
        for i,entry in enumerate(records(folder/name,split='heldout'),1):
            queries=entry['questions']
            key='T_all' if name==TEMPORAL else ('CF_dev' if i<=200 else 'CF_unseen')
            stats[key].add(queries,parser)
    return {'maximum_relations':LIMIT,'splits':{k:v.report() for k,v in stats.items()}}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    args=cli.parse_args()
    print(json.dumps(audit(args.source),sort_keys=True,indent=2))
