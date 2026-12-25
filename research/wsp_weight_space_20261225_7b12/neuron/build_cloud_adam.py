"""Build private source-bound Colab shards; no model execution or new entropy."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import base64,gzip,hashlib,io,json,lzma,pickle
from pathlib import Path
import numpy as np
import cloud_features
import matched_adam
import io_tools as c

HERE=Path(__file__).resolve().parent
RESTORED=HERE.parent/'root/transfer/qp_originals'


def payload_base():
    dr=HERE/'development_inputs_v1';recovery=c.load(dr/'RESULT.json')
    assert recovery['completed']
    d=c.load(dr/'DATASET.json',recovery['dataset'])
    qp=c.load(RESTORED/'code/QP_PROTOCOL_V3.json')
    frozen=c.load(RESTORED/'runs/qp_constraint_freeze_v2/TARGETS_V2.json',qp['constraint_freeze'])
    source_root=RESTORED/'materials/source_closure/selected/event/inputs/original_sources'
    sources={name:c.read(source_root/name) for name in cloud_features.WHITELIST}
    H=np.concatenate([np.load(io.BytesIO(c.read(dr/x['features']['file'],x['features'])),allow_pickle=False) for x in d['cases']])
    pins={name:{k:identity[k] for k in ('bytes','sha256')} for name,identity in d['global_arrays'].items()}
    pins['H']=c.pin(H.astype('<f8').tobytes())
    packed,badpins={},{}
    for law,identity in qp['bad_masks'].items():
        raw=gzip.decompress(c.read(dr/identity['file'],identity));badpins[law]=c.pin(raw)
        a=np.frombuffer(raw,dtype='u1');assert a.size==76984*6
        packed[law]=np.packbits(a,bitorder='little').tobytes()
    model=c.load(HERE/'inputs/e6.json.gz')
    code={name:c.read(HERE/name) for name in ('matched_adam.py','cloud_features.py','cloud_adam_worker.py','environment_setup.py')}
    return dict(model=model,original_sources=sources,original_source_pins={n:c.pin(b) for n,b in sources.items()},
        selected_AST_pins={n:cloud_features.selected(b,n)[1] for n,b in sources.items()},
        cases=[{k:x[k] for k in ('name','states','start','public')} for x in d['cases']],
        array_pins=pins,bad_masks_bitpacked=packed,bad_uncompressed_pins=badpins,
        parent_theta_pin={k:qp['parent_theta'][k] for k in ('bytes','sha256')},
        targets={x['id']:x for x in frozen['targets'] if x['ordinal'] in qp['active_ordinals']},
        code=code),qp,recovery


def all_arms(qp):
    return [dict(id='adam_t%03d_g%d'%(target,index),target_id='target_%03d'%target,configuration=cfg)
            for target in qp['active_ordinals'] for index,cfg in enumerate(matched_adam.frozen_grid())]


def launcher(raw):
    packed=lzma.compress(raw,preset=9);b85=base64.b85encode(packed).decode()
    prefix="""import os,time,sys,base64,lzma,pickle,hashlib
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
"""
    text=prefix+'DATA='+repr(b85)+'\n'
    text+="b=base64.b85decode(DATA);assert hashlib.sha256(b).hexdigest()=="+repr(hashlib.sha256(packed).hexdigest())+'\n'
    text+="raw=lzma.decompress(b);assert hashlib.sha256(raw).hexdigest()=="+repr(hashlib.sha256(raw).hexdigest())+'\n'
    text+="p=pickle.loads(raw)\nfrom pathlib import Path\ns=Path('_wsp_frozen_source');s.mkdir(exist_ok=False)\n"
    text+="for n,b in p['code'].items():\n assert hashlib.sha256(b).hexdigest()==p['protocol']['code_pins'][n]['sha256'];(s/n).write_bytes(b)\n"
    text+="sys.path.insert(0,str(s.resolve()))\nfrom cloud_adam_worker import run\nrun(p)\n"
    return text.encode(),dict(compressed=c.pin(packed),payload=c.pin(raw))


def main():
    payload,qp,recovery=payload_base();arms=all_arms(qp)
    assert len(arms)==44
    protocol=dict(schema='hepta-matched-adam-development44-v1',mode='formal_development',
        worlds=177,states=76984,arms=arms,grid=matched_adam.frozen_grid(),
        selected_known_feasible_target_ordinals=qp['active_ordinals'],
        previous_90_target_exclusion_cost_not_repeated_or_hidden=True,
        radius_exact=qp['radius_exact'],epsilon_exact=qp['epsilon_exact'],tie_margin_exact=qp['tie_margin_exact'],
        rounding_guard_exact=qp['rounding_guard_exact'],numpy_version='2.3.5',
        model_canonical_pin=c.pin(c.encoded(payload['model'])),
        code_pins={n:c.pin(b) for n,b in payload['code'].items()},
        original_source_pins=payload['original_source_pins'],selected_AST_pins=payload['selected_AST_pins'],
        array_pins=payload['array_pins'],bad_uncompressed_pins=payload['bad_uncompressed_pins'],
        parent_theta_pin=payload['parent_theta_pin'],all_arms_pin=c.pin(c.encoded(arms)),
        cases_pin=c.pin(c.encoded(payload['cases'])),targets_pin=c.pin(c.encoded(payload['targets'])),
        input_recovery=dict(protocol=recovery['protocol'],dataset=recovery['dataset']),
        budgets=dict(per_shard_CPU_seconds=540,per_shard_wall_seconds=570,AS_bytes=2*1024**3,
                     per_shard_artifact_logical_bytes=32*1024**2,single_core=True),
        comparison='same frozen labels and147 domain, known feasible11 target subset; no whole research cost equivalence',
        selection='only after complete44: originalActor allstate bothlaw safety and exact root PMFs; mean>parent,pooledrisk<=parent,calls<=parent both laws; maximum minimum-law mean gain, then minimum exact delta norm2, then id; E6 if none',
        research_NDU=dict(gamma='1/4',c='1/100',amortized_edit_cost='0',physical_compute_price='UNKNOWN'),
        no_confirmation_before_candidate_freeze=True,new_worlds=0,entropy_calls=0,production_adoption=False,
        failure_rule='save incomplete shard; no changed-key replay, sample replacement, candidate reselection, or automatic budget increase')
    protocol['execution_revision']=dict(number=4,previous_protocol_sha256=c.pin(c.read(HERE/'cloud_development44_v3/DEVELOPMENT44_PROTOCOL.json'))['sha256'],
        change='Python3.13 ast.dump(show_empty=True) reproduces frozen3.12 empty-list serialization; no AST source/definition/model/grid/label/budget change',
        dependencies=dict(numpy='2.3.5',threadpoolctl='3.6.0'),installation_timeout_seconds=120)
    protocol['inherited_completed_shard0']=dict(source=c.load(HERE/'cloud_development44_v3/BUILD_RECEIPT.json')['shards'][0]['source'],
        result=c.pin(c.read(HERE.parent/'root/runs/adam_shard0_v3/SHARD_RESULT.zip')),arms=24,rerun=False)
    protocol['failed_predecessor_shard1']=dict(summary=c.pin(c.read(HERE.parent/'root/runs/adam_shard1_colab_v3/SUMMARY.json')),
        reason='Python3.13 AST dump optional-empty-list serialization mismatch before any Actor or optimizer call',arms_completed=0)
    protocol['ast_serialization_contract']='full-source SHA unchanged; selected AST includes optional empty lists on3.13+;3.12 legacy default unchanged; all original frozen AST pins retained'
    destination=HERE/'cloud_development44_v4';destination.mkdir(exist_ok=False)
    c.save(destination,'DEVELOPMENT44_PROTOCOL.json',protocol)
    receipts=[]
    for shard,selected in ((1,arms[24:]),):
        p=dict(protocol,shard=shard,arms=selected,shard_expected_arms=len(selected))
        item=dict(payload,protocol=p)
        source,metadata=launcher(pickle.dumps(item,protocol=5))
        assert len(source)<=262144,('source capacity',len(source))
        receipt=c.save(destination,'SHARD_%d.py'%shard,source,binary=True)
        receipts.append(dict(shard=shard,arms=len(selected),source=receipt,**metadata))
    c.save(destination,'BUILD_RECEIPT.json',dict(protocol=c.pin(c.encoded(protocol)),shards=receipts,
        new_worlds=0,model_forward_calls=0,gradient_steps=0,raw_private_payload_not_for_Git=True))
    print(json.dumps(receipts,indent=2))


if __name__=='__main__':main()
