"""Replay pinned evidence cell with original model profiles, without starting other processes."""
import collections
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
FAMILIES=('static','markov','forced_switch')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok,why='invariant'):
    if not ok:
        raise ValueError(why)


def open_release(source):
    global q,model
    source=Path(source).resolve()
    spec=json.loads((ROOT/'source.json').read_text('utf8'))
    for path,oid in spec['blobs'].items():
        data=(source/path).read_bytes()
        require(hashlib.sha1(('blob %d'%len(data)).encode()+bytes([0])+data).hexdigest()==oid,path)
    sys.path.insert(0,str(source))
    from tools.hcsn.evidence_cell_20261230 import qualify as q,model
    for m,module in sys.modules.copy().items():
        if m.startswith('tools.hcsn.') and getattr(module,'__file__',None):
            require(Path(module.__file__).resolve().is_relative_to(source),'foreign source')
    files=source/'tools/hcsn/evidence_cell_20261230/results'
    idx=json.loads((files/'INDEX.json').read_text())
    table={row['stored_filename']:row for row in idx['files']}
    def verified(n):
        raw=(files/n).read_bytes()
        require(len(raw)==table[n]['bytes'] and digest(raw)==table[n]['sha256'],n)
        return raw
    cells={}
    for name,constructed in model.make_pair().items():
        raw=verified('evidence_'+name+'.npz')
        cells[name]=q.Stem.loads(raw)
        require(constructed.identity==cells[name].identity and raw==constructed.dumps(),'weight identity')
    return cells,files,table,verified


def report(source):
    cells,files,table,verified=open_release(source)
    ref=json.loads(verified('QUALIFICATION.json'))
    require(q.source_hashes()==ref['source_sha256'])
    require(model.edit_relation(cells)==ref['model_edit'])
    profiles={key:model.duration_report(c,key) for key,c in cells.items()}
    require(profiles==ref['duration_reports'])
    decay={name:p['boundary_decay'][0] for name,p in profiles.items()}
    counts={}
    checks=collections.Counter()
    swaps=collections.Counter()
    data=hashlib.sha256()
    archive=hashlib.sha256()
    change=collections.Counter()
    verified('EPISODES.jsonl.gz')
    q.CALLS.clear()
    with gzip.open(files/'EPISODES.jsonl.gz','rb')as reader:
        for family in FAMILIES:
            for pair in range(128):
                seq=list(q.episode_pair(family,pair))
                for z in seq:
                    line=reader.readline()
                    archive.update(line)
                    refrow=json.loads(line)
                    require((family,pair,z['mirror'])==(refrow['family'],refrow['pair'],refrow['mirror']))
                    data.update(f"{family}:{pair}:{z['mirror']}:".encode())
                    data.update(np.ascontiguousarray(z['inputs'],dtype='<f8').tobytes())
                    require(q.array_hash(z['inputs'])==refrow['input_hash'])
                    require(z['nuisance_hash']==refrow['nuisance_hash'])
                    require(z['observations'].tolist()==refrow['observations'] and
                            z['truth'].tolist()==refrow['truth_for_evaluation'])
                    score=q.baseline_scores(family,z['observations'],decay)
                    for name,cell in cells.items():
                        rec,_=q.cell_episode(cell,z['inputs'],False)
                        for key,value in rec.items():
                            checks[name+'_'+key+'_differences']+=int(value!=refrow['cells'][name][key])
                        score['hcsn_'+name]=rec['score']
                        score['erased_'+name]=rec['erased_score']
                    score['known_family_router']=score['hcsn_slow' if family=='static'else 'hcsn_fast']
                    y=int(z['truth'][-1])
                    pred={name:q.sign(v)for name,v in score.items()}
                    check={k:int(v==y)for k,v in pred.items()}
                    require(y==refrow['target'] and set(pred)==set(refrow['predictions']))
                    checks['all_score_differences']+=sum(v!=refrow['scores'][k]for k,v in score.items())
                    checks['all_prediction_differences']+=sum(v!=refrow['predictions'][k]for k,v in pred.items())
                    checks['episodes']+=1
                    for group in ('all',family):
                        for k,v in score.items():
                            c=counts.setdefault(group,{}).setdefault(k,collections.Counter())
                            c.update(dict(correct=check[k],wrong=1-check[k],episodes=1,ties=int(v==0),
                                          positive_predictions=int(v>0),negative_predictions=int(v<=0)))
                    a,b=check['hcsn_fast'],check['hcsn_slow']
                    swaps[('both_correct' if b else 'loss') if a else ('repair' if b else 'both_wrong')]+=1
                    change[family]+=int(np.count_nonzero(np.diff(z['observations'])))
        require(not reader.read(1))
    require(data.hexdigest()==ref['dataset_input_sha256'])
    require(archive.hexdigest()==ref['episode_records_sha256']==table['EPISODES.jsonl.gz']['uncompressed_sha256'])
    for group in counts.values():
        for c in group.values():
            c['accuracy']=c['correct']/c['episodes']
    require(dict(swaps)==ref['fast_to_slow']['all'])
    require(counts==ref['counts'])
    return dict(original_commit=ref['protocol_commit'],profiles={k:c.identity for k,c in cells.items()},
                runtime=cells['fast'].runtime,quality_matches=True,paired_swaps=dict(swaps),
                counts={g:{name:c['correct']for name,c in rows.items()}for g,rows in counts.items()},
                observations_changed=dict(change),checks=dict(checks),original_cpu_calls_replayed=dict(q.CALLS),
                dataset_digest=data.hexdigest(),all_rows_hash=archive.hexdigest())


def record(name,obj):
    raw=(json.dumps(obj,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode()
    path=ROOT/name
    if '--check' in sys.argv[2:]:
        require(path.read_bytes()==raw,'mismatch '+name)
    else:
        with path.open('xb')as f:
            f.write(raw)
    print(name,len(raw),digest(raw))


if __name__=='__main__':
    os.umask(0o077)
    record('past.json',report(sys.argv[1]))
