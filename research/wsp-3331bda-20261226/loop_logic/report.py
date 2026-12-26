"""Verify continuous coverage, then aggregate. Never serialize benchmark content."""
from evaluate import (np, TASKS, checked, load_runner, file_sha, summarize, score,
                      HERE, argparse, json, sha256, Path)
from collections import Counter, defaultdict
import ast
import math
import re

PLAN_SHA = 'b0678ed89fce0716ab68c7a120a80be11ed5f8f705a87f5ed0066559d9cdd236'


def check_log(path, phase, ranges):
    log = [json.loads(line) for line in path.read_text().splitlines()]
    meta, summary = log[0], log[-1]
    assert meta['phase']==phase
    for name, h in meta['pins'].items():
        assert file_sha(HERE/name)==h, name
    cases = defaultdict(list)
    for entry in log[1:-1]:
        task=entry.pop('task')
        cases[task].append(entry)
    assert set(cases)==set(ranges)
    for task, (start, stop, _) in ranges.items():
        assert [r['i'] for r in cases[task]]==list(range(start,stop))
        assert summarize(cases[task])==summary['summary'][task]
    return meta,summary,dict(cases)


def reference_boolean(prompt):
    """Independent Boolean parser. Only constants, unary not, and/or, and groups."""
    q = ' '.join(prompt.split())
    if not q.endswith(' is'):
        raise ValueError('unexpected suffix')
    def walk(node):
        if isinstance(node,ast.Constant) and type(node.value) is bool:
            return node.value
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,ast.Not):
            return not walk(node.operand)
        if isinstance(node,ast.BoolOp) and isinstance(node.op,(ast.And,ast.Or)):
            values=[walk(v) for v in node.values]
            return all(values) if isinstance(node.op,ast.And) else any(values)
        raise ValueError('unexpected Boolean syntax')
    return str(walk(ast.parse(q[:-3].strip(),mode='eval').body))


def reference_dyck(prompt):
    """Independent stack check on the supplied prefix."""
    if 'Input:' not in prompt:
        raise ValueError('unexpected prefix')
    body=prompt.rsplit('Input:',1)[1]
    close={'(':')','[':']','{':'}','<':'>'}
    stack=[]
    for token in body.split():
        if token in close:
            stack.append(close[token])
        elif not stack or stack.pop()!=token:
            raise ValueError('invalid bracket prefix')
    return ' '.join(reversed(stack))


def compare_reference(task,records):
    ids = Counter()
    for row in records:
        try:
            predicted=(reference_boolean if task==TASKS[0] else reference_dyck)(row['input'])
        except (ValueError,SyntaxError):
            ids['unsupported']+=1
            continue
        ids['agree' if predicted==row['target'] else 'disagree']+=1
    return dict(ids)


def distribution(values):
    if not values:
        return None
    return dict(min=min(values),median=float(np.median(values)),max=max(values))


def topology(root,task):
    path=root/'weights/networks'/(task+'.npz')
    count=Counter()
    peak=0.
    with np.load(path,allow_pickle=False) as z:
        keys=[name[:-6] for name in z if name.endswith('.shape')]
        for module in keys:
            shape=z[module+'.shape']
            idx=z[module+'.idx']
            v=z[module+'.val']
            assert v.size==idx.size and np.unique(idx).size==len(idx)
            assert np.isfinite(v).all()
            if v.size:
                peak=max(peak,float(abs(v).max()))
                assert min(idx)>=0 and int(max(idx))<math.prod(map(int,shape))
            count['dense_elements']+=math.prod(map(int,shape))
            count['stored_elements']+=v.size
            count['nonzero']+=int(np.count_nonzero(v))
            count['changed_if_stored_fp32']+=int(np.count_nonzero(v.astype('f').astype(float)!=v))
            if module=='emb.pos':
                count['position_nonzero']+=int(np.count_nonzero(v))
    return dict(count,largest_abs=peak)


def score_work(mod, cfg, n, m):
    """Count scores actually formed by the upstream none and prefix paths."""
    if m==cfg['max_new'] or (m>0 and n+m-1>=cfg['max_tokens']):
        return None
    heads=sum(len(layer) for layer in cfg['layers'])
    loops=lambda length:mod.loops(cfg['loops'],n,length)
    if cfg['mask']=='none':
        return heads*sum(loops(j)*j*j for j in range(n,n+m+1))
    if cfg['mask']=='prefix':
        return heads*loops(n)*(n*n + m*n + m*(m+1)//2)
    raise ValueError('unsupported mask')


def capacity_bound(mod, task, cfg, dataset):
    """Structural counterexamples outside the released tests, no inference."""
    io=cfg['io']
    if task==TASKS[1]:
        fixed=dataset[0]['input'].rsplit('Input:',1)[0]+'Input: '
        depth=cfg['max_new']+1
        example=fixed+' '.join(['(']*depth)
        answer=reference_dyck(example)
        prompt_size=len(mod.prompt(task,io,example))
        char_bound=max(len(mod.answer(task,io,[i])) for i in range(len(io['vocab'])))
        assert char_bound==1 and prompt_size<=cfg['max_tokens']
        assert len(answer.replace(' ',''))==depth>char_bound*cfg['max_new']
        return dict(task=task,depth=depth, prompt_tokens=prompt_size,
                    canonical_characters=len(answer),minimum_closing_characters=depth,
                    max_generated_characters=cfg['max_new']*char_bound)
    if task==TASKS[0]:
        expression='not '*512+'True is'
        tokens=mod.prompt(task,io,expression)
        assert len(tokens)>cfg['max_tokens']
        return dict(task=task,negations=512,prompt_tokens=len(tokens),limit=cfg['max_tokens'])
    return None


def inspect_corpus(mod, task, dataset, rows, official, root):
    net=mod.load(task)
    cfg=net['cfg']
    io=cfg['io']
    tokens,unknown,work=[],0,[]
    alphabet={v for v in io.get('vocab',io.get('out_vocab')) if len(v)==1}
    out_of_reach=0
    encoded = defaultdict(Counter)
    for i, raw in enumerate(dataset):
        ids=mod.prompt(task,io,raw['input'])
        n=len(ids)
        tokens.append(n)
        max_chars=min(cfg['max_new'],cfg['max_tokens']-n+1)
        if len(raw['target'])>max_chars or any(c not in alphabet for c in raw['target']):
            out_of_reach+=1
        if task in TASKS[:2]:
            unknown+=sum(t[0]==io['unk'] for t in ids)
        else:
            unknown+=sum(t[1:-1].count(io['code_other']) for t in ids)
        encoded[sha256(np.asarray(ids,dtype='<i8').tobytes())][raw['target']]+=1
        if i>=len(rows):
            continue
        r=rows[i]
        if 'tokens' in r:
            assert r['tokens']==n
        if 'metric' in r:
            cost=score_work(mod,cfg,n,r['generated'])
            if cost is not None:
                work.append(cost)
            if r['literal']:
                # A raw equality record must agree with every scoring convention.
                assert all(score(task,raw['target'],raw['target'],official)[k]
                           for k in ('literal','folded','metric'))
    coverage=summarize(rows)
    coverage.update(cpu_ms=distribution([r['cpu_ms'] for r in rows]),
        input_tokens=distribution(tokens[:len(rows)]),generated_ids=distribution(
            [r['generated'] for r in rows if 'generated' in r]),
        total_score_elements=sum(work),score_counted_cases=len(work),
        nonliteral_indices={cat:[r['i'] for r in rows if r['category']==cat]
                            for cat in coverage['categories'] if cat!='literal'})
    corpus=dict(released=len(dataset),input_tokens=distribution(tokens),
        unreachable_literal_by_length_or_alphabet=out_of_reach,
        context_oversize=sum(n>cfg['max_tokens'] for n in tokens),
        unknown_char_occurrences=int(unknown),unique_encoded=len(encoded),
        conflicting_label_groups=sum(len(g)>1 for g in encoded.values()),
        min_literal_errors_from_token_aliasing=sum(sum(g.values())-max(g.values()) for g in encoded.values()))
    if task in TASKS[:2]:
        corpus['independent_symbolic_check']=compare_reference(task,dataset)
    # Public receipts contain no item-level outputs, digests of low-entropy
    # labels, answer lengths or prompts. One flag per source index.
    marks={'literal':'E','official_format':'F','layout_only':'L','mismatch':'M',
           'timeout':'T','nonfinite':'N','context':'C','exception':'X'}
    receipt=dict(start_index=rows[0]['i'],end_exclusive=rows[-1]['i']+1,
        flags=''.join(marks[r['category']] for r in rows),
        input_tokens=[r.get('tokens') for r in rows],loops=[r.get('loops') for r in rows])
    return dict(full_corpus=corpus, evaluated=coverage,coverage=receipt,
        synthetic_capacity_bound=capacity_bound(mod,task,cfg,dataset),
        network=dict(width=cfg['d_model'],layers=len(cfg['layers']),
          heads=sum(len(layer) for layer in cfg['layers']),mask=cfg['mask'],
          max_tokens=cfg['max_tokens'],max_new=cfg['max_new'],loop_rule=cfg['loops'],
          **topology(root,task)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('pilot',type=Path)
    parser.add_argument('extension',type=Path)
    parser.add_argument('--data-root',type=Path)
    args=parser.parse_args()
    assert file_sha(HERE/'extension.json')==PLAN_SHA
    extra=json.loads((HERE/'extension.json').read_text())
    m1,s1,initial=check_log(args.pilot,'pilot',{k:[0,2,240] for k in TASKS})
    m2,s2,continued=check_log(args.extension,'extension',extra['ranges'])
    for key in ('numpy','python'):
        assert m1[key]==m2[key]
    mod=load_runner(args.root)
    dataset,official=checked(args.data_root)
    details={}
    for key in TASKS:
        combined=initial[key]+continued[key]
        assert [row['i'] for row in combined]==list(range(len(combined)))
        details[key]=inspect_corpus(mod,key,dataset[key],combined,official,args.root)
    final=dict(pins={**m2['pins'],'report.py':file_sha(HERE/'report.py'),'reproduce.py':file_sha(HERE/'reproduce.py')},
             numpy=m1['numpy'],python=m1['python'],pilot=s1,extension=s2,tasks=details)
    print(json.dumps(final,indent=1,allow_nan=False))


if __name__=='__main__':
    main()
