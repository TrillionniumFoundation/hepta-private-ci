"""Forty-eight cache-free forward calls. All per-item values remain in memory."""
from pathlib import Path
import sys,json,math,itertools,zlib
from counter import HERE,sha,encode,load,UPSTREAM,SLOTS,WEIGHTS,TASKS
from analyse import END,table,PHASES

KEYS=('digit_set','answer_given_digit','end_given_answer')


def summarize(values):
    a=list(values)
    return dict(mean=math.fsum(a)/len(a),positive=sum(x>0 for x in a),negative=sum(x<0 for x in a))


def combine(base,both,field):
    """Bit order: low bit selects digit gate, next bit content, high bit after-answer stop."""
    n=len(base)
    assert n==len(both) and n
    results=[]
    for mask in range(8):
        out=[math.prod((b if mask>>j&1 else a)[field][j] for j in range(3))
             for a,b in zip(base,both,strict=True)]
        results.append(out)
    total=[sum(r) if field=='greedy' else math.fsum(r) for r in results]
    factors=[0]*3
    for order in itertools.permutations(range(3)):
        mask=0
        for j in order:
            new=mask|1<<j
            factors[j]+=total[new]-total[mask]
            mask=new
    assert math.isclose(sum(factors)/6,total[7]-total[0],abs_tol=1e-12)
    result=dict(totals=total,sixfold_margins=dict(zip(KEYS,factors,strict=True)))
    if field=='greedy':
        result['paired']=table(results[0],results[-1])
    return result


def aggregate(base,both):
    assert len(base)==len(both)
    out=dict(n=len(base),greedy=combine(base,both,'greedy'),categorical=combine(base,both,'prob'))
    for key,rows in [('base',base),('both',both)]:
        logparts={name:math.fsum(v['log'][i] for v in rows)/len(rows) for i,name in enumerate(KEYS)}
        out[key]=dict(log_mean=logparts,total_log_mean=math.fsum(logparts.values()),
            gate_pass=[sum(v['greedy'][i] for v in rows) for i in range(3)],
            stages_mean=[math.fsum(v['prob'][i] for v in rows)/len(rows) for i in range(3)],
            stop_wrong_argmax=sum(v['other_end'] for v in rows),
            stop_wrong_mean=math.fsum(v['other_prob'] for v in rows)/len(rows),
            stop_wrong_logmean=math.fsum(v['other_log'] for v in rows)/len(rows),
            exact_cache=sum(v['canonical'] for v in rows),
            wider_cache=sum(v['official'] for v in rows),
            first_disagrees=sum(v['first_diff'] for v in rows),
            cache_event_disagrees=sum(int(v['canonical']!=math.prod(v['greedy'])) for v in rows))
    paired=lambda f:summarize(f(b)-f(a) for a,b in zip(base,both,strict=True))
    out['differences']=dict(log_parts=[paired(lambda x:x['log'][j]) for j in range(3)],
        log_total=paired(lambda x:math.fsum(x['log'])),end_correct=paired(lambda x:x['prob'][2]),
        end_wrong=paired(lambda x:x['other_prob']),
        end_interaction=paired(lambda x:x['prob'][2]-x['other_prob']),
        margin_correct=paired(lambda x:x['end_margin']),margin_wrong=paired(lambda x:x['other_margin']))
    out['natural']=table([v['official'] for v in base],[v['official'] for v in both])
    out['canonical']=table([v['canonical'] for v in base],[v['canonical'] for v in both])
    for i,key in enumerate(KEYS):
        out[key]=table([v['greedy'][i] for v in base],[v['greedy'][i] for v in both])
    out['end_given_wrong']=table([v['other_end'] for v in base],[v['other_end'] for v in both])
    return out


def append_digit(x,targets,wrong):
    import torch
    digit=torch.tensor([[15+(v+int(wrong))%10] for v in targets],dtype=x['input_ids'].dtype)
    return dict(input_ids=torch.cat([x['input_ids'],digit],dim=1),
                attention_mask=torch.cat([x['attention_mask'],torch.ones_like(digit,dtype=x['attention_mask'].dtype)],dim=1))


def stop(z):
    import torch
    values=z.double()
    top=values.argmax(1).tolist()
    end=values[:,list(END)]
    logp=(end.logsumexp(1)-values.logsumexp(1)).tolist()
    values[:,list(END)]=-math.inf
    margin=(end.max(1).values-values.max(1).values).tolist()
    return [(int(a in END),b,c) for a,b,c in zip(top,logp,margin,strict=True)]


def run(up):
    batches,provenance=load(up.OUT)
    model,tok,tensors,meta=up.boot()
    config=json.loads((up.OUT/'config.json').read_bytes())
    assert config['meta']==meta and meta['tasks']==TASKS and tuple(up.END)==END
    tasks=up.probes()
    assert len(tasks)==40
    count=0
    def eval_one(x):
        nonlocal count
        up.headroom()
        out=up.next_token(model,x)
        count+=1
        assert count<=48
        return out
    records={}
    for arm in ('base','both'):
        records[arm]=[]
        with up.change(tensors,arm) as digest:
            assert digest==WEIGHTS[arm]
            for j,rows in up.groups(tasks):
                given=batches[arm,'next',j]
                natural=batches[arm,'off',j]
                targets=[int(r['target']) for r in rows]
                x=up.batch(tok,[r['query'] for r in rows],False)
                assert sha(x['input_ids'].numpy().tobytes())==given['inputs']==natural['inputs']
                z=eval_one(x)
                assert sha(z.numpy().tobytes())==given['logits']
                logits=z.double()
                digits=logits[:,15:25]
                gate_log=(digits.logsumexp(1)-logits.logsumexp(1)).tolist()
                content_log=z[:,15:25].double().log_softmax(-1).tolist()
                gate_ids=logits.argmax(1).tolist()
                content_ids=digits.argmax(1).tolist()
                assert gate_ids==given['argmax'] and content_ids==given['restricted']
                assert content_log==given['scores']
                truth=stop(eval_one(append_digit(x,targets,False)))
                wrong=stop(eval_one(append_digit(x,targets,True)))
                for i,y in enumerate(targets):
                    seq=natural['ids'][i]
                    first=gate_ids[i]
                    greedy=[int(15<=first<=24),int(content_ids[i]==y),truth[i][0]]
                    assert greedy[0]*greedy[1]==int(first==15+y)
                    logs=[gate_log[i],content_log[i][y],truth[i][1]]
                    assert all(math.isfinite(v) and v<=1e-12 for v in logs)
                    canonical=int(len(seq)==2 and seq[0]==15+y and seq[1] in END)
                    official=up.outcome(seq,128,False,tok,str(y))['correct']
                    assert canonical<=official
                    records[arm].append(dict(greedy=greedy,log=logs,prob=list(map(math.exp,logs)),
                        end_margin=truth[i][2],other_end=wrong[i][0],other_log=wrong[i][1],
                        other_prob=math.exp(wrong[i][1]),other_margin=wrong[i][2],canonical=canonical,
                        official=official,first_diff=int(seq[0]!=first)))
                print('verified',arm,j,flush=True)
    assert count==48 and all(len(v)==40 for v in records.values())
    assert all(sha(z[0].tobytes())==h for z,h in zip(tensors,WEIGHTS['base'],strict=True))
    up.verify_assets()
    group={}
    for tag in ('all',*dict.fromkeys(r['kind'] for r in tasks)):
        groups=[[v for v,row in zip(records[arm],tasks,strict=True) if tag=='all' or row['kind']==tag]
               for arm in ('base','both')]
        group[tag]=aggregate(*groups)
    return dict(source=provenance,groups=group,checks=dict(forwards=count,first_logits=16,
        forced_correct=16,forced_wrong=16,restored=True,generated=False),
        scripts={k:sha((HERE/k).read_bytes()) for k in ['counter.py','analyse.py','forward.py']})


def main(path):
    assert all(sha(Path(k).read_bytes())==h for k,h in UPSTREAM.items())
    sys.path.insert(0,str(Path.cwd()))
    import probe as up
    doc=run(up)
    raw=encode(doc)
    with path.open('xb') as f:
        f.write(zlib.compress(raw,9))
    print(json.dumps(dict(receipt=sha(raw),calls=doc['checks'],greedy=doc['groups']['all']['greedy'])))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main(Path(sys.argv[1]))
