"""Bind saved real weights and source files before the full runtime experiment."""
from dataclasses import asdict
import itertools
import json
from pathlib import Path
import shutil
import sys

HERE=Path(__file__).resolve().parent
REPO=Path('/tmp/hcsn_85cbbb4d4f72/hepta-current')
PRIOR=Path('/tmp/hcsn_85cbbb4d4f72')
sys.dont_write_bytecode=True
sys.path.insert(0,str(REPO))
import numpy as np
from tools.hcsn.stem_cell_20261229.model import Event
from export_heads import export
from native_loader import PinnedNative, sha
from provider import Metadata, FRESHNESS, TIMING, PROVIDER_ID, PROVIDER_SPEC, canonical, digest, grid_envelope
from runtime import load_chain


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def prepare(root):
    root.mkdir(parents=True,exist_ok=False)
    (root/'models').mkdir()
    old_spec=json.loads((PRIOR/'stateful_owner_probe/INPUT_BINDINGS.json').read_text())
    frozen=REPO/'tools/hcsn/stem_cell_20261229'
    assert all(sha(frozen/name)==expected for name,expected in old_spec['source_sha256'].items())
    source_dirs=[PRIOR/'qualification_v3/adopted',PRIOR/'feature_growth_probe/run_v1/freshness-model',
                 PRIOR/'feature_growth_probe/run_v1/timing-model']
    model_specs=[]
    for stage,source in enumerate(source_dirs):
        manifest=json.loads((source/'manifest.json').read_text())
        expected=manifest.get('weights_file_sha256',manifest.get('weights_sha256'))
        assert sha(source/'weights.npy')==expected
        relative=f'models/stage-{stage}-weights.npy'
        shutil.copyfile(source/'weights.npy',root/relative)
        write(root/f'models/stage-{stage}-source-manifest.json',manifest)
        model_specs.append(dict(stage=stage,source_model_id=manifest['model_id'],
            source_schema_id=manifest.get('feature_schema_id',digest(dict(features=manifest['feature_names']) if stage==0 else {})),
            weights_path=relative,weights_file_sha256=expected,encoder_generation=stage+1))
    for a,b in zip(model_specs,model_specs[1:]):
        old=np.load(root/a['weights_path'],allow_pickle=False)
        new=np.load(root/b['weights_path'],allow_pickle=False)
        assert new[:,:,:old.shape[-1]].tobytes()==old.tobytes()
    implementation={name:sha(HERE/name) for name in ('provider.py','runtime.py','native_loader.py','hia_worker.py','export_heads.py')}
    artifact=PRIOR/'stateful_owner_probe/native-build'
    native={name:sha(artifact/name) for name in ('hcsn_state_readout.so','hcsn_state_readout.core.json','build.json')}
    bindings=dict(schema='hepta.hcsn.growth-runtime.bindings.v1',frozen_repository=str(REPO),
        frozen_source_sha256=old_spec['source_sha256'],implementation_sha256=implementation,
        implementation_digest=digest(implementation),models=model_specs,provider_id=PROVIDER_ID,
        native_artifact=str(artifact),native_sha256=native,worker_path=str(HERE/'hia_worker.py'),
        objective_digest=digest('bounded-explicit-growth-runtime-qualification-v1'))
    backend=PinnedNative(artifact,root/'identity-native',native)
    models=load_chain(root,bindings,'scope:identity',backend)
    for spec,model in zip(model_specs,models,strict=True):
        exported=export(model)
        relative=f'models/stage-{model.stage}-heads.json'
        write(root/relative,exported)
        spec.update(runtime_model_id=model.model_id,feature_schema_id=model.schema_id,
            encoder_digest=model.encoder_digest,heads_path=relative,heads_sha256=sha(root/relative))
    assert sum(backend.native_calls.values())==0
    backend.write_observations()
    write(root/'BINDINGS.json',bindings)
    protocol=json.loads((PRIOR/'feature_growth_probe/run_v1/protocol.json').read_text())
    cases=[]
    def case(stage,group,events,metadata,expected):
        name=f'{group}:{len(cases)}'
        cases.append(dict(stage=stage,partition=name,group=group,expected=expected,
            frames=[dict(event=e if isinstance(e,dict) else asdict(e),metadata=grid_envelope(m))
                    for e,m in zip(events,metadata,strict=True)]))
    for stage in (0,1,2):
        for old in protocol['old_cases']:
            case(stage,'legacy',old['events'],[Metadata(),Metadata()],old['expected_after'])
    grid=protocol['freshness_grid']
    for h,r,e,u,a in itertools.product(grid['horizon'],grid['risk'],grid['evidence'],grid['uncertainty'],grid['age']):
        events=[Event(risk=r,evidence=e,dt=h),Event(risk=r,evidence=e,uncertainty=u,dt=.17)]
        for stage in (1,2):
            case(stage,'freshness',events,[Metadata(),Metadata(FRESHNESS,a)],'OBSERVE')
        case(2,'affordable',events,[Metadata(),Metadata(TIMING,a,3.,3.)],'OBSERVE')
    grid=protocol['timing_grid']
    for h,a,r,e in itertools.product(grid['horizon'],grid['age'],grid['remaining'],grid['excess']):
        case(2,'timing',[Event(evidence=0.,dt=h),Event(evidence=0.,dt=.17)],
             [Metadata(),Metadata(TIMING,a,r,r+e)],'WAIT')
    write(root/'RAW_CASES.json',cases)
    binary=HERE.parent/'growth_runtime_build/debug/hcsn-growth-runtime-probe'
    frozen_protocol=dict(schema='hepta.hcsn.growth-runtime.protocol.v1',bindings_sha256=sha(root/'BINDINGS.json'),
        raw_cases_sha256=sha(root/'RAW_CASES.json'),source_sha256={p.name:sha(p) for p in HERE.glob('*.py')},
        rust_source_sha256={p.name:sha(p) for p in (HERE/'harness').glob('*.rs')},
        binary=str(binary),binary_sha256=sha(binary),provider_spec=PROVIDER_SPEC,
        feature_absolute_error_budget=3e-6,head_absolute_error_budget=4e-5,
        partitions=len(cases),events=len(cases)*2,
        denominators=dict(legacy_protocol_cases=27,new_manual_rules=2,
            freshness_grid_configurations=48,timing_grid_configurations=72,affordable_grid_configurations=48,
            note='repeated model versions and duplicated boolean coordinates are not independent tasks'),
        native_scope='HIA renewal, twelve lowpass calls, original26 and full expanded readout; host analytic coefficients and metadata predicates',
        optimizer_steps=0,backward_calls=0,production_adoption=False)
    write(root/'PROTOCOL.json',frozen_protocol)
    print(json.dumps(dict(root=str(root),partitions=len(cases),events=2*len(cases),bindings_sha256=sha(root/'BINDINGS.json'))))


if __name__=='__main__':
    prepare(Path(sys.argv[1]).resolve())
