"""Post-freeze check and partition of errors. Never drives a parser or backend decision."""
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


def read(path):
    return json.loads(path.read_bytes())


def classify(guess,start,chain):
    if not guess:
        return 'abstain'
    ident,path=guess
    if ident!=start:
        return 'different_start'
    if path==chain:
        return 'exact'
    if len(path)<len(chain):
        return 'short'
    if len(path)>len(chain):
        return 'long'
    if sorted(path)==sorted(chain):
        return 'same_relations_different_order'
    return 'different_relations_equal_length'


def review(folder,report):
    results=read(report/'RESULTS.json')
    dev=read(report/'DEV.json')
    capacity=read(report/'CAPACITY.json')
    check(results['splits']['CF_dev']==dev['splits']['CF_dev'],'development equality')
    check(results['lexicon_sha256']==dev['lexicon_sha256'],'unchanged vocabulary')
    for name in (CF,TEMPORAL):
        check(sha256((folder/name).read_bytes()).hexdigest()==results['file_sha256'][name],
              'source integrity')
    parser=Parser.from_folder(folder)
    errors={s:Counter() for s in results['splits']}
    exact_by_wording={s:Counter() for s in errors}
    grouped={s:Counter() for s in errors}
    for name in (CF,TEMPORAL):
        for i,entry in enumerate(records(folder/name,split='heldout'),1):
            guesses=[parser.parse(q) for q in entry['questions']]
            triples=entry['triples']
            start=triples[0][0]
            chain=tuple(row[1] for row in triples)
            key='T_all' if name==TEMPORAL else ('CF_dev' if i<=200 else 'CF_unseen')
            for pos,pred in enumerate(guesses,1):
                tag=classify(pred,start,chain)
                errors[key][tag]+=1
                exact_by_wording[key][pos]+=int(tag=='exact')
                if pred:
                    grouped[key][len(pred[1])]+=1
    for name,block in results['splits'].items():
        total=block['all']
        cap=capacity['splits'][name]
        check(errors[name]['exact']==total['joint_correct'],'joint')
        check(sum(errors[name].values())==total['questions'],'partition')
        check(exact_by_wording[name][1]==total['first_correct'],'first wording')
        depths={str(k):v for k,v in grouped[name].items()}
        check(depths==total['emitted_depths']==cap['raw_depths'],'raw chain lengths')
        check(sum(v for k,v in grouped[name].items() if k>4)==cap['per_question']['over_limit'],
              'capacity')
        for key,value in total.items():
            sub=[stats[key] for h,stats in block.items() if h!='all']
            if type(value) is int:
                check(value==sum(sub),'depth subtotal')
            if type(value) is dict:
                check(Counter(value)==sum((Counter(u) for u in sub),Counter()),'depth histogram')
    return dict(outcome=errors,exact_by_question_position=exact_by_wording)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('report_directory',type=Path)
    args=cli.parse_args()
    print(json.dumps(review(args.source,args.report_directory),sort_keys=True,indent=2))
