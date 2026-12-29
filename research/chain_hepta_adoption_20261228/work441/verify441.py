"""Offline validation from a source-free extract, no source execution required."""
import base64
import hashlib
import json
from pathlib import Path
import zlib

def require(ok):
    if not ok:
        raise ValueError('inconsistent P441 projection')

def sha(data):
    return hashlib.sha256(data).digest()

class Cursor:
    def __init__(self, data, magic=b''):
        self.data, self.i = data, 0
        require(self.take(len(magic)) == magic)
    def take(self,n):
        j = self.i
        self.i += n
        require(self.i <= len(self.data))
        return self.data[j:self.i]
    def num(self,n):
        return int.from_bytes(self.take(n),'big')
    def frame(self):
        return self.take(self.num(4))
    def indexes(self):
        return [self.num(2) for _ in range(self.num(2))]
    def end(self):
        require(self.i == len(self.data))

def cells(v):
    # Independently decode the committed public TCV1 fixture. No model bytes stored.
    data = zlib.decompress(base64.b64decode(v['wire_zlib_b64'], validate=True))
    require(len(data)==2413==v['wire_bytes'] and sha(data).hex()==v['wire_sha256'])
    require(hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+data).hexdigest()==v['commitment_sha512'])
    outer=Cursor(data,b'TCV1')
    model, env = outer.frame(), outer.frame()
    inner=Cursor(model,b'TMR1')
    core=inner.frame()
    require(inner.take(32)==sha(b'trnm.cell-model-router-roster.v1\0\0\0') and inner.num(1)==0)
    inner.end()
    require(sha(b'trnm.cell-model-release-root.v1\0'+model).hex()==v['model_root'])
    env_id=sha(b'trnm.cell-dependency-closure.v1\0'+env)
    require(env_id.hex()==v['environment_closure'])
    inventory={}
    def context(cur,runtime):
        require(cur.take(cur.num(1))==b'complete-version-test')
        for code in range(1,5):
            require(cur.take(32)==bytes([code])*32)
        require(cur.take(32)==runtime)
    def closure(raw,runtime,generation,root,entries):
        cur=Cursor(raw,b'TCD1')
        require(cur.num(8)==generation and cur.take(32)==bytes([generation+5])*32)
        sub=Cursor(cur.frame(),b'TCR1')
        context(sub,runtime)
        ids=[sub.take(32) for _ in range(sub.num(4))]
        sub.end()
        require(cur.indexes()==[root] and cur.num(2)==len(entries))
        seen=[]
        for name,kind,seed,deps in entries:
            require(cur.take(cur.num(2)).decode('ascii')==name and cur.num(1)==kind)
            key, payload_id, size = cur.take(32),cur.take(32),cur.num(8)
            require(cur.indexes()==deps and size==32769 and key not in inventory)
            # Synthesize one 251-byte periodic test file at a time, independently of the encoder.
            period=bytes((n&255) for n in range(seed,seed+251))
            payload=(period*131)[:size]
            require(sha(payload)==payload_id)
            inventory[key]=(name,payload,runtime)
            seen.append(key)
        require(ids==sorted(seen))
        cur.end()
    closure(env,bytes([5])*32,1,1,[('libraries.bin',6,11,[]),('runtime.bin',6,12,[0])])
    closure(core,env_id,2,0,[('base.bin',1,21,[1]),('tokenizer.json',2,22,[])])
    require(outer.num(2)==len(inventory)==4)
    pieces={}
    for key in sorted(inventory):
        raw=outer.frame()
        require(key==sha(b'trnm.cell-manifest.v1\0'+raw))
        cur=Cursor(raw,b'TCM1')
        name,payload,runtime=inventory[key]
        context(cur,runtime)
        require(cur.num(8)==len(payload) and cur.take(32)==sha(payload) and cur.num(4)==16384)
        sizes=[]
        for _ in range(cur.num(4)):
            size=cur.num(4)
            offset=sum(sizes)
            require(sha(payload[offset:offset+size])==cur.take(32))
            sizes.append(size)
        require(sizes==[16384,16384,1])
        cur.end()
        pieces[name]=sizes
    outer.end()
    total=sum(map(sum,pieces.values()))
    scans=sum(map(len,pieces.values()))
    require(total==131076==v['payload_bytes'] and scans==12==v['chunk_scans'])
    return dict(wire_bytes=len(data),body_bytes=total,inventory=pieces,checked_leaves=scans,
                manifest_count=len(inventory),file_closures=2,network_requests=0,model_execution=False)

def growth(v):
    c=v['devnet']
    limit=int(c['pow_limit_hex'],16)
    require(limit==int(c['initial_target_hex'],16)==2**255-1)
    epoch,scale=c['retarget_interval'],c['retarget_factor']
    spacing=c['target_spacing_seconds']
    depth, multiplier = c['confirmation_depth'],c['confirmation_work_multiplier']
    require((epoch,spacing,scale,depth,multiplier)==(16,10,4,6,6))
    nominal=(epoch-1)*spacing
    # Illustrative replay of integer arithmetic, with t0=1 and test-relative timestamps.
    t=[1]+list(range(2,17))+list(range(161,762,40))+list(range(771,822,10))
    require(len(t)==38)
    target=limit
    work=[0]
    for h in range(1,38):
        if h % epoch==0:
            elapsed=max((nominal+scale-1)//scale,min(nominal*scale,t[h-1]-t[h-epoch]))
            target=max(1,min(limit,target*elapsed//nominal))
        work.append((1<<256)//(target+1))
    def row(h):
        delta=sum(work[h+1:h+7])
        threshold=multiplier*work[h]
        return dict(included=h,depth=6,work=work[h],subsequent_work=delta,threshold=threshold,
                    arithmetic_met=(6>=depth and delta>=threshold))
    normal,retarget=row(1),row(31)
    require(normal['arithmetic_met'] and (normal['subsequent_work'],normal['threshold'])==(12,12))
    require(not retarget['arithmetic_met'] and (retarget['subsequent_work'],retarget['threshold'])==(12,42))
    require(v['policy']==dict(confirmation='probabilistic-depth-and-work-policy',
        fork_choice='maximum-fully-validated-cumulative-required-work',quality_weighted_chainwork=False,validator_voting=False))
    require(len(v['flags'])==6 and not any(v['flags'].values()))
    ci=v['historical_native']
    require([x['artifact'] for x in ci]==[17919531726,17922745514])
    for x in ci:
        require(not x['finite_target'])
        require(x['phases']==[dict(confirmed=int(y),final_stage_present=y,ended=y,target=y) for y in (True,False)])
    return dict(arithmetic_only=[normal,retarget], archived_finite_targets_met=sum(x['finite_target'] for x in ci),
                archived_reports=len(ci),archived_final_stage_seen_by_position=[sum(x['phases'][i]['final_stage_present'] for x in ci) for i in range(2)],
                current_node_run=False)

def models(v):
    rows=v['rows']
    controls=v['controls']
    candidates=v['candidates']
    cfg=v['profile']
    parent=v['genesis']
    require(not v['fresh'] and cfg['not_mainnet'] and not cfg['production_activation'])
    require(rows==25 and len(candidates)==3 and len(controls)==4)
    for row in [parent]+controls+candidates:
        require(0<=row['hits']<1<<rows and sum(row['routed'])==rows)
    counts=[r['hits'].bit_count() for r in controls]
    require(counts==[18,19,19,19] and parent['hits'].bit_count()==3)
    reports=[]
    for c in candidates:
        baseline=max(counts+[parent['hits'].bit_count()])
        correct=c['hits'].bit_count()
        score=cfg['max_evidence_score']*max(0,correct-baseline)//rows
        ops=c['operations']
        size=242+sum(2+520*rank for target,rank in ops)
        require(size==c['payload_bytes'] and c['model_bytes']==48+2*5*3*257)
        require((correct,score)==(c['declared_correct'],c['declared_score']))
        require(c['routed']==[0,25,0] and c['enabled']&2)
        reports.append(dict(stage=c['stage'],correct=correct,comparator=baseline,score=score,
            meets_score_floor_only=score>=cfg['minimum_adoption_score'],
            fixes_vs_parent=(c['hits'] & ~parent['hits']).bit_count(),
            losses_vs_parent=(parent['hits'] & ~c['hits']).bit_count(),
            router_counts=c['routed'],enabled=c['enabled'],ILF3_bytes=size))
        parent=c
    require([x['score'] for x in reports]==[200000,40000,0])
    require([x['enabled'] for x in candidates]==[7,2,3])
    for key in ('matrix_sha256','predictions_sha256'):
        require(candidates[0][key]!=candidates[1][key]==candidates[2][key])
    require(len({x['identity_tuple_sha256'] for x in candidates})==3)
    return dict(rows=rows,genesis_correct=3,controls_correct=counts,candidates=reports,
                neutral_matrix_and_predictions_unchanged=True,distinct_routing_slots_used_per_candidate=[1,1,1],
                model_cells_compared_in_projection=3*5*3*257,native_receipt_or_adoption_tested=False)

def main():
    raw=Path(__file__).with_name('projection441.json').read_bytes()
    require(sha(raw).hex()=='5dec43b8a5c59462bfa0fb9c9d89e0f450a0ad19431d864482bf6882a58b0538')
    v=json.loads(raw)
    require(v['commit']=='660e56ddb933c9a30740599d86ea932d07dc6f5e' and len(v['files'])==33)
    require(len(v['checks'])==2 and all(r['exit']==0 for r in v['checks']))
    require(v['checks'][1]['tests']==1 and v['checks'][1]['observed']=='OK')
    e=v['evidence']
    require(e['pinned_inputs']==17 and len(e['authority'])==4 and not any(e['authority'].values()))
    require(e['reference']!=v['commit'])
    links=v['links']
    require(len(links)==7)
    for key, span in links.items():
        require(span['spec'] in v['files'] and span['entry'] in v['files'])
        require(span['invoked_by_selected_python']==(key in ['framing','score_input','successor']))
        require(len(bytes.fromhex(span['span_sha256']))==32)
    report=dict(documented_entries={key:span['symbol'] for key,span in links.items()},commit=v['commit'],tree=v['tree'],source_rehash_count=33,
                documentation_plan_prior_only=v['plan_prior_metadata']['blob'],
                upstream_python_checks_recorded=v['checks'],growth=growth(v),v5=models(v['v5']),
                TCV1=cells(v['cells']),four_propositions=dict(reference=e['reference'],
                    static_pins=e['pinned_inputs'],authorized_count=sum(e['authority'].values()),external_history_replayed=False))
    print(json.dumps(report,indent=2,sort_keys=True))

if __name__=='__main__':
    main()
