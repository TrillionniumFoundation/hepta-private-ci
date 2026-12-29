"""Measure parsing only. No answer, rewritten facts, or per-item output."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from .dataset import CF,TEMPORAL,records,vocabulary,digest,check
    from .frontend import Parser
else:
    from dataset import CF,TEMPORAL,records,vocabulary,digest,check
    from frontend import Parser

LEX_SHA=('9a01c638e5b09fa23d3b88c377224436d12e4e47d6075cc665b594af648972ab',
         'bc34ea6dce8420c0e26c381e35588021d397cbb85f7901041dd04281485fae61')


def ratio(n,d):
    return round(n/d,9) if d else None


class Stats:
    def __init__(self):
        self.n=Counter()
        self.lengths=Counter()
        self.reasons=Counter()
        self.digest=sha256()

    def add(self,preds,errors,vote,gold):
        n=self.n
        self.digest.update((json.dumps([preds,errors,vote],separators=(',',':'))+'\n').encode())
        n['cases']+=1
        n['questions']+=len(preds)
        hits=preds.count(gold)
        n['any_correct']+=hits>0
        n['all_correct']+=hits==len(preds)
        n['first_correct']+=preds[0]==gold
        n['first_emitted']+=preds[0] is not None
        n['consensus_correct']+=vote==gold
        n['consensus_emitted']+=vote is not None
        n['joint_correct']+=hits
        for pred,why in zip(preds,errors,strict=True):
            if pred is None:
                self.reasons[why]+=1
            else:
                start,path=pred
                self.lengths[len(path)]+=1
                n['emitted']+=1
                n['start_correct']+=start==gold[0]
                n['chain_correct']+=path==gold[1]
                n['depth_correct']+=len(path)==len(gold[1])

    def report(self):
        n=self.n
        check(sum(self.lengths.values())==n['emitted'],'accounting length')
        check(sum(self.reasons.values())+n['emitted']==n['questions'],'accounting abstention')
        check(n['joint_correct']<=min(n['start_correct'],n['chain_correct'])<=n['emitted'],
              'accounting components')
        check(n['all_correct']<=n['first_correct']<=n['any_correct']<=n['cases'],'accounting case')
        check(n['consensus_correct']<=n['consensus_emitted']<=n['cases'],'accounting consensus')
        out={k:n[k] for k in (
            'cases questions any_correct all_correct first_correct first_emitted '
            'consensus_correct consensus_emitted joint_correct emitted start_correct '
            'chain_correct depth_correct').split()}
        return dict(**out,emitted_depths=dict(self.lengths),abstained=dict(self.reasons),
                    prediction_sha256=self.digest.hexdigest(),
                    accuracy=ratio(n['joint_correct'],n['questions']),
                    coverage=ratio(n['emitted'],n['questions']),
                    accuracy_if_emitted=ratio(n['joint_correct'],n['emitted']),
                    consensus_accuracy=ratio(n['consensus_correct'],n['cases']),
                    consensus_accuracy_if_emitted=ratio(n['consensus_correct'],n['consensus_emitted']))


def evaluate(folder,mode):
    vocab=vocabulary(folder)
    hashes=tuple(map(digest,vocab))
    check(hashes==LEX_SHA,'vocabulary integrity')
    parser=Parser(*vocab)
    result={'source_commit':'fb43dadc2d8cd19d08ce81c63d957b59deb3f3cd',
            'mode':mode,'lexicon_counts':list(map(len,vocab)),'lexicon_sha256':hashes}
    files=(CF,) if mode=='dev' else (CF,TEMPORAL)
    if mode=='heldout':
        result['file_sha256']={f:sha256((folder/f).read_bytes()).hexdigest() for f in files}
    groups={}
    for file in files:
        for pos,entry in enumerate(records(folder/file,split=mode),1):
            queries=entry['questions']
            check(queries and all(type(q) is str and q for q in queries),'queries')
            preds=[parser.parse(q) for q in queries]
            errors=[parser.explain(q)['reason'] if pred is None else None
                    for q,pred in zip(queries,preds,strict=True)]
            vote=parser.consensus(queries)
            # Gold, position, source and depth are used only by the scorer.
            triples=entry['triples']
            check(triples and all(len(t)==3 for t in triples),'triples')
            gold=triples[0][0],tuple(t[1] for t in triples)
            split='T_all' if file==TEMPORAL else ('CF_dev' if pos<=200 else 'CF_unseen')
            if split not in groups:
                groups[split]={'all':Stats()}
            group=groups[split]
            key=str(len(triples))
            if key not in group:
                group[key]=Stats()
            for stat in (group['all'],group[key]):
                stat.add(preds,errors,vote,gold)
    expected={'CF_dev':200}
    if mode=='heldout':
        expected.update({'CF_unseen':2800,'T_all':1868})
    check({k:v['all'].n['cases'] for k,v in groups.items()}==expected,'split extent')
    result['splits']={k:{g:s.report() for g,s in v.items()} for k,v in groups.items()}
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    options=cli.add_mutually_exclusive_group(required=True)
    options.add_argument('--dev',action='store_true')
    options.add_argument('--heldout',action='store_true')
    args=cli.parse_args()
    print(json.dumps(evaluate(args.source,'dev' if args.dev else 'heldout'),
                     indent=2,sort_keys=True))
