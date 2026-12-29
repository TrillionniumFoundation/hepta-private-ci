"""Replay the archived numeric checks without HIA, checkpoint files or Rust."""
import argparse
from hashlib import sha256
import json
from math import fsum,isclose
from pathlib import Path

import numpy as np
from archive import report,ENDS,METHODS
from stage import inputs,lane0,digest,read,require,HEADS,D,B,L,F,Q,PARENT,PROTOCOL,ORIGINALS
from tools.hcsn.device_readout_20261228.emit import basis
from tools.hcsn.renewal_evidence_20261228.program import roles
from tools.hcsn.rust_consume_20261228.exercise import oracle

HERE=Path(__file__).resolve().parent
BODY='625ae5b890715878a9e7c1c2df545638aebc272aaee3dbe0e118a82d1477e32e'


def rows(path):
    return list(map(json.loads,path.read_bytes().splitlines()))


def vector(value,n,limit):
    require(type(value)==list and len(value)==n and
            all(type(v)==int and -limit<=v<=limit for v in value),'integer vector')
    return value


def same(a,b):
    if type(a)!=type(b):
        return False
    if isinstance(a,dict):
        return a.keys()==b.keys() and all(same(a[k],b[k]) for k in b)
    if isinstance(a,list):
        return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    if isinstance(a,float):
        return isclose(a,b,rel_tol=0,abs_tol=2e-15)
    return a==b


def head_arrays(target):
    c=basis(D)
    w,b=zip(*(roles(c,name) for name in HEADS))
    base=np.ascontiguousarray(np.vstack(w)),np.concatenate(b)
    children=[]
    for s,entry in enumerate(target['rows']):
        patch=np.r_[base[0][8]/np.float32(2),np.float32((s+4)/12)]
        require(digest(patch)==entry['patch'] and patch.nbytes==4100,'independent candidate')
        children.append((patch[None,:-1],patch[-1:]))
    return base,children


def check_stream(task,stream,stored,target,base,children):
    rolling=bytes(32)
    s=sum(task['y'][:4])
    entry=target['rows'][s]
    q=np.vstack([lane0(task,end) for end in ENDS])
    h=np.array([vector(row['h'],D,8*Q) for row in stream],dtype='<i8')
    parent=oracle(h,*base)
    child=oracle(h,*children[s])[:,0]
    require(len(stream)==16 and type(stored['take'])==bool,'length')
    filled=[]
    for t,r in enumerate(stream):
        require(r['repo']==task['repo'] and r['input_number']==t+1,'row order')
        require(vector(r['q'],32,Q)==q[t].tolist(),'input')
        rolling=sha256(rolling+q[t].tobytes()).digest()
        require(r['prefix_sha256']==rolling.hex(),'prefix')
        require(vector(r['parent'],28,1024*Q)==parent[t].tolist(),'parent')
        vector(r['logits'],28,1024*Q)
        vector(r['previous'],8,2049*Q)
        require(r['candidate_q24']==(None if t<3 else int(child[t])) and
                r['patch']==(None if t<3 else entry['patch']) and
                r['proposed']==(None if t<3 else entry['weight_sha256']),'proposal')
        active=entry['weight_sha256'] if t>=8 and stored['take'] else PARENT
        require(r['active']==active and r['generation']==1+(t>=8),'activation')
        filled.append(dict(r,candidate_q24=int(child[t])))
    calculated=report(task,filled,stored['gate'])
    require(same(calculated,stored),'report')
    return calculated


def check_stages(repo,metadata,panel,streams):
    require(metadata['source_model']==PARENT and metadata['protocol']==PROTOCOL and
            metadata['originals']==ORIGINALS and metadata['head_order']==HEADS and
            metadata['script']==digest(HERE/'archive.py'),'archive identity')
    pin=next(row for row in rows(repo/'research/hcsn_internal_edit_20261228/build.jsonl')
             if row['size']=='0.1B')
    prev=[digest(np.full((L,D,2),F//2,dtype='<i8'))]*B
    committed=None
    for stage,end in zip(metadata['stages'],ENDS,strict=True):
        require(stage['initial_commit']==committed and stage['previous_state_sha256']==prev and
                stage['positions']==[end-3,end] and stage['end']==end and
                stage['repo_order']==[t['repo'] for t in panel],'continuity')
        committed=stage['commit']
        require(stage['body_sha256']==BODY and stage['parent']==PARENT and
                stage['parent_manifest']==pin['parent'] and stage['drive_install']==pin['manifest'] and
                stage['generation']==1+(end>8),'model generation')
        for key,name in [('script','stage.py'),('heads_script','heads.py'),('gate_script','decision.py')]:
            require(stage[key]==digest(HERE/name),'script')
        for key,src in [('affine','renewal_evidence_20261228/q24_gemv.hepta'),
                        ('layers','renewal_evidence_20261228/q27_layers.hepta'),
                        ('stream','clock_20261228/q29_stream.hepta')]:
            require(stage['builds'][key]['source_sha256']==ORIGINALS[src],'native body')
        head=stage['head_builds']
        require(head['heads']==stage['builds']['affine'] and
                head['edit']['source_sha256']==ORIGINALS['owner_tick_20261228/edit.hepta'] and
                head['owner']['source_sha256']==digest(HERE/'owner.hepta'),'head builds')
        for val in (head['owner'],stage['builds']['stream']):
            require(val['core_sha256']==val['second_core'],'frontends')
        require(stage['q24_macs']==4*B*(D*32+4*L*D*D) and
                stage['q24_rows']==4*B*(1+4*L)*D and stage['state_pairs']==4*B*L*D and
                stage['stream_calls']==B*L,'counts')
        chunk=[s[end-4:end] for s in streams]
        for name,out in [('h','hidden'),('q','inputs')]:
            data=np.array([[r[name] for r in s] for s in chunk],dtype='<i8')
            require(stage[out]==digest(data),'chunk')
        frames=[[r['state_q29_sha256'] for r in s] for s in chunk]
        prev=[s[-1] for s in frames]
        require(frames==stage['frame_hashes'] and stage['state_sha256']==prev,'carry chronology')


def sealed_json(item):
    return sha256(json.dumps(item,sort_keys=True,allow_nan=False).encode('ascii')).hexdigest()


def check_commits(metadata,panel,streams,stored,children):
    """Regenerate the exact JSON bytes of the four native readout commits."""
    stage_hashes=[]
    for stage in metadata['stages']:
        end=stage['end']
        original={k:v for k,v in stage.items()
                  if k not in ('commit','head_builds','heads_script','gate_script')}
        records=[]
        for t,events,report in zip(panel,streams,stored,strict=True):
            s=sum(t['y'][:4])
            part=events[end-4:end]
            h=np.array([r['h'] for r in part],dtype='<i8')
            logits=[r['logits'] for r in part]
            proposed=oracle(h,*children[s])[:,0].tolist()
            item=part[-1]
            shifted=[2*q-Q for q in item['logits'][8:12]]+item['logits'][4:8]
            records.append(dict(repo=t['repo'],successes=s,patch=item['patch'],
                  proposed=item['proposed'],parent=[r['parent'] for r in part],candidate=proposed,
                  qualify=None if end==4 else report['gate'],active=item['active'],scores=logits,
                  previous=[r['previous'] for r in part],forecast=shifted))
        commit=dict(end=end,script=stage['heads_script'],gate=stage['gate_script'],
                    meta=sealed_json(original),state_file=stage['state_file'],
                    state_sha256=stage['state_sha256'],heads=stage['heads'],rows=records,
                    builds=stage['head_builds'])
        require(sealed_json(commit)==stage['commit'],'commit digest')
        stage_hashes.append(stage['commit'])
    return stage_hashes



def verify(repo,directory):
    panel,target=inputs(repo)
    raw=rows(directory/'TRAJECTORY.jsonl')
    stored=rows(directory/'SCORES.jsonl')
    metadata=read(directory/'STAGES.json')
    require(len(raw)==B*16 and len(stored)==B,'coverage')
    streams=[raw[16*i:16*i+16] for i in range(B)]
    base,children=head_arrays(target)
    checked=[check_stream(t,r,s,target,base,children)
             for t,r,s in zip(panel,streams,stored,strict=True)]
    check_stages(repo,metadata,panel,streams)
    check_commits(metadata,panel,streams,stored,children)
    return panel,target,streams,checked,metadata


def summary(repo,directory):
    panel,target,streams,checked,meta=verify(repo,directory)
    stages=meta['stages']
    p=[r['repo'] for r in checked if r['take']]
    def measures(m):
        diffs=[r['test'][m][0]-r['test']['never'][0] for r in checked]
        return dict(brier=fsum(r['test'][m][0] for r in checked)/B,
                    risk=fsum(r['test'][m][1] for r in checked)/B,
                    improved=sum(x<0 for x in diffs),tied=diffs.count(0.),
                    worse=sum(x>0 for x in diffs))
    return dict(repositories=B,trajectory_rows=B*16,unique_inputs=len({r['inputs'] for r in checked}),
        targets=B*7,failures=sum(t['y'][9:].count(0) for t in panel),
        total={k:sum(s[k] for s in stages) for k in
               ['q24_macs','q24_rows','stream_calls','state_pairs','elapsed_ns']},
        body_max_rss_kib=max(s['max_rss_kib'] for s in stages),
        adopted=p,adopted_brier_and_risk_change={r['repo']:[a-b for a,b in
             zip(r['test']['admit'],r['test']['never'])] for r in checked if r['take']},
        native_gate_certain=sum(r['gate']['words'][0]!=2 for r in checked),
        float_consensus=sum(r['take']==r['gate']['float_decision'] for r in checked),
        box_robust=sum(r['stability']['all_accept' if r['take'] else 'all_reject'] for r in checked),
        max_mix_delta=max(abs(a-b) for r in checked for a,b in
                           zip(r['estimates']['always'],r['estimates']['readonly'])),
        methods={m:measures(m) for m in METHODS},
        files={k:digest(directory/k) for k in ('SCORES.jsonl','TRAJECTORY.jsonl','STAGES.json')})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('directory',type=Path)
    a=p.parse_args()
    print(json.dumps(summary(a.repo,a.directory),indent=2,allow_nan=False))
