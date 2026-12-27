"""Run in the sealed generation directory. Never export token IDs, text or activations."""
from pathlib import Path
from analyse import ARMS,PAIRS,PHASES,CAP,CUTS,END,EXIT,prepare,analyse
import json,sys,hashlib,zlib,math

HERE=Path(__file__).resolve().parent
TASKS='b3600878290c6cf07c929fd76ac381e4214b9949aeaf92bf0dd4e785c0d5226b'
BEFORE=['ef60d2c687bab19464dca9c8bfd7777e46ad226df0c9e25643b0bab04b5a1cca',
        '638eedeb701b94aa861f4438e615c07ec6c60ee703db1bfee2de577bb6498c3e']
AFTER=['82e2d733ea64feaeb4af93a1e065641d3df98b494a8b7576ef2f52e90fe2ee53',
       '8ef3c61bc36af113ad58e89dbb0a4a14dcba5a45cb750c15ab515c82ddd12eb2']
WEIGHTS=dict(base=BEFORE,both=AFTER,lower=[AFTER[0],BEFORE[1]],upper=[BEFORE[0],AFTER[1]])
UPSTREAM={'driver.py':'631084410ad510bed0fcebae8635b1edb0a7bd996b1f80eb54e8a4f25114ccc0',
    'probe.py':'4dabebc97f5c99f9f54f30deed575ab365ccf016eca5dda243625a4dd9c9995d',
    'tasks.py':'9408207c6412f3cc4d507431cf1b6bb4e2fb1ab59e041e43abc3f89791680682',
    'acquire.py':'2573058ec646498ba69a9040150efe74749ed9d04c3852e133362f5ffa47e659'}
SLOTS=tuple(range(0,40,5))
JOBS={'tokens':(ARMS,('next',)),'primary':(('base','both'),PHASES),'single':(('lower','upper'),PHASES)}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def read(path):
    raw=path.read_bytes()
    body=json.loads(raw)
    assert encode(body)==raw
    return body,sha(raw)


def load(out):
    cfg,config=read(out/'config.json')
    meta=cfg['meta']
    assert cfg['batch']==5 and cfg['length']==CAP
    assert cfg['probe']==UPSTREAM['probe.py'] and meta['code']==UPSTREAM['driver.py']
    assert meta['tasks']==TASKS and meta['revision']=='2fc06364715b967f1860aea9cf38778875588b17'
    assert meta['weight']=='04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696'
    assert meta['bundle']=='e5bc919c70c0712aec973945d43fcf4af95726aeac66f35cd40f8f398e4c5673'
    assert meta['unique_parameters']==852985920 and meta['trainable']==0
    assert meta['device']=='cpu' and meta['attn']=='eager' and meta['layers']==24
    seals={}
    batches={}
    inputs={}
    forward=set()
    for job,(arms,phases) in JOBS.items():
        doc,digest=read(out/(job+'.json'))
        assert doc['job']==job and doc['restored'] and doc['base_verified'] and not doc['activation']
        assert doc['inputs']==config
        expected={f'{a}-{p}-{j:02d}.json':(a,p,j) for a in arms for p in phases for j in SLOTS}
        assert len(doc['records'])==len(expected)==32 and set(dict(doc['records']))==set(expected)
        seals[job]=digest
        forward.add(doc['reloaded'])
        for name,h in doc['records']:
            key=expected[name]
            arm,phase,j=key
            record,d=read(out/name)
            assert d==h and record['digest']==sha(encode(record['body']))
            info=record['body']
            assert info['context']==dict(config=config,arm=arm,phase=phase,j=j,weights=WEIGHTS[arm])
            assert key not in batches
            item=info['result']
            assert inputs.setdefault((phase,j),item['inputs'])==item['inputs']
            batches[key]=item
    assert len(batches)==96 and forward=={batches['base','next',0]['logits']}
    assert all(inputs['next',j]==inputs['off',j] for j in SLOTS)
    return batches,dict(config=config,tasks=TASKS,upstream=UPSTREAM,receipts=seals,
                        batches=len(batches),forward=next(iter(forward)),weights=WEIGHTS)


def compute(up,tok):
    tasks=up.probes()
    assert up.digest(tasks)==up.PIN==TASKS and len(tasks)==40
    assert tuple(up.END)==END and up.THINK_END==EXIT and up.GROUP==5 and up.LENGTH==CAP
    batches,provenance=load(up.OUT)
    expected={}
    for phase in PHASES:
        for j,group in up.groups(tasks):
            prompt=up.batch(tok,[r['query'] for r in group],phase=='on')
            expected[phase,j]=sha(prompt['input_ids'].numpy().tobytes())
    records={p:{} for p in PHASES}
    stats={}
    checked=0
    for k in ARMS:
        digits=all_vocab=match=0
        top=[]
        for j in SLOTS:
            batch=batches[k,'next',j]
            for i,(a,b,line) in enumerate(zip(batch['argmax'],batch['restricted'],batch['scores'],strict=True)):
                assert len(line)==10 and b==max(range(10),key=lambda x:line[x])
                assert abs(sum(math.exp(x) for x in line)-1)<1e-12
                truth=int(tasks[j+i]['target'])
                digits+=int(b==truth)
                all_vocab+=int(a==15+truth)
                top.append(a)
            assert i==4
        assert len(top)==40
        for phase in PHASES:
            values=[]
            for j in SLOTS:
                sealed=batches[k,phase,j]
                assert sealed['inputs']==expected[phase,j] and len(sealed['ids'])==5
                for i,z in enumerate(sealed['ids']):
                    assert all(type(x) is int and 0<=x<len(tok) for x in z)
                    target=int(tasks[j+i]['target'])
                    record=prepare(z,phase=='on',target,tok)
                    if phase=='off':
                        match+=int(z[0]==top[j+i])
                    for limit in CUTS:
                        ref=up.outcome(z,limit,phase=='on',tok,str(target))
                        point=record.point(limit)
                        assert all(point[key]==v for key,v in ref.items())
                        if record.first<=limit:
                            forced=z[:record.first-1]+[END[-1]]
                            trial=up.outcome(forced,limit,phase=='on',tok,str(target))
                            assert trial['format']==1 and trial['correct']==point['early']
                        checked+=1
                    values.append(record)
            assert len(values)==40
            records[phase][k]=values
        stats[k]=dict(digit=digits,top1=all_vocab,cached_start_agrees=match)
    return dict(source=provenance,first=stats,natural_audits=checked,
                scripts={k:sha((HERE/k).read_bytes()) for k in ['counter.py','analyse.py']},
                analysis=analyse(records,tok),generated=False)


def main(dest):
    assert all(sha(Path(k).read_bytes())==h for k,h in UPSTREAM.items())
    sys.path.insert(0,str(Path.cwd()))
    import probe as up
    up.verify_assets()
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(str(up.ROOT),local_files_only=True,trust_remote_code=False,padding_side='left')
    assert (tok.pad_token_id,tok.eos_token_id)==END and tok.encode('</think>',add_special_tokens=False)==[EXIT]
    assert all(tok.encode(str(i),add_special_tokens=False)==[15+i] for i in range(10))
    doc=compute(up,tok)
    raw=encode(doc)
    with dest.open('xb') as f:
        f.write(zlib.compress(raw,9))
    print(json.dumps(dict(receipt=sha(raw),bytes=len(raw),checks=doc['natural_audits'],
          comparisons={p:doc['analysis'][p]['pairs']['base_both']['128']['cells']['correct'] for p in PHASES})))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main(Path(sys.argv[1]))
