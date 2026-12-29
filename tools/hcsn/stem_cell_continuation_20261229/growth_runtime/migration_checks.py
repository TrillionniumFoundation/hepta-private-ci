"""Execute explicit cross-process growth migration, retained requests and fail-closed cases."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

from provider import Metadata, FRESHNESS, TIMING, canonical, grid_envelope


def main(root):
    protocol=json.loads((root/'PROTOCOL.json').read_text())
    bindings=json.loads((root/'BINDINGS.json').read_text())
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1'}
    def frame(dt,metadata=Metadata()):
        return dict(event=dict(risk=0.,evidence=0.,progress=0.,uncertainty=0.,budget=1.,dt=dt),
                    metadata=grid_envelope(metadata))
    def invoke(stage,partition,raw,expected=None,**extra):
        job=dict(stage=stage,partition=partition,frame=raw,expected_anchor=expected,
            bindings_sha256=protocol['bindings_sha256'],python=sys.executable,**extra)
        process=subprocess.run([protocol['binary'],str(root)],input=json.dumps(job),text=True,
            capture_output=True,check=True,env=env,timeout=30)
        return dict(job=job,response=json.loads(process.stdout))
    migrated=[]
    previous=None
    for stage,raw in enumerate([frame(17.),frame(.17,Metadata(FRESHNESS,3.)),frame(.17,Metadata(TIMING,3.,1.,2.))]):
        extra={} if stage==0 else dict(migration=dict(source_stage=stage-1,anchor=previous))
        receipt=invoke(stage,'explicit-migration',raw,**extra)
        assert receipt['response']['ok'],receipt
        previous=receipt['response']['anchor']
        migrated.append(receipt)
    old=invoke(0,'explicit-migration',frame(.2),migrated[0]['response']['anchor'])
    assert old['response']['ok'] and old['response']['worker']['encoder_generation']==1
    old27=invoke(1,'explicit-migration',frame(.3,Metadata(FRESHNESS,1.)),migrated[1]['response']['anchor'])
    assert old27['response']['ok'] and old27['response']['worker']['encoder_generation']==2
    negatives=[]
    for kind in ('generation','encoder','input-digest'):
        receipt=invoke(2,'negative-'+kind,frame(.25),negative=kind)
        assert not receipt['response']['ok'] and receipt['response']['driver_calls']==0
        negatives.append(receipt)
    for kind in ('provider','hidden-legacy','unsupported-profile'):
        raw=frame(.25)
        if kind=='provider': raw['metadata']['provider_id']='0'*64
        if kind=='hidden-legacy': raw['metadata']['metadata']['observation_age_seconds']=0.
        if kind=='unsupported-profile': raw['metadata']=grid_envelope(Metadata(FRESHNESS,3.))
        receipt=invoke(0 if kind=='unsupported-profile' else 2,'negative-'+kind,raw)
        assert not receipt['response']['ok']
        assert receipt['response']['worker']['native_calls']==dict(renewal_step=0,lowpass_q24=0,dense_readout=0)
        negatives.append(receipt)
    for kind,kwargs in [
        ('old-anchor',dict(stage=0,partition='explicit-migration',expected=migrated[0]['response']['anchor'])),
        ('witness-scope',dict(stage=0,partition='explicit-migration',expected=old['response']['anchor'],negative='witness-scope')),
        ('skip-predecessor',dict(stage=2,partition='negative-skip',migration=dict(source_stage=0,anchor=old['response']['anchor'])))]:
        receipt=invoke(raw=frame(.2),**kwargs)
        assert not receipt['response']['ok']
        negatives.append(dict(kind=kind,**receipt))
    source=migrated[0]['response']
    source_path=root/'store/states'/f"{source['checkpoint']['state_file_sha256']}.json"
    for kind in ('direct-old-state','wrong-state-content','wrong-state-scope'):
        stage=2 if kind=='direct-old-state' else 0
        work=root/'negative-worker'/kind
        work.mkdir(parents=True)
        request=dict(root=str(root),stage=stage,scope='scope:growth:explicit-migration',
            bindings_sha256=protocol['bindings_sha256'],encoder_digest=bindings['models'][stage]['encoder_digest'],
            state_path=str(source_path),state_content_digest=source['checkpoint']['state_content_digest'],
            migration=None,output_state_path=str(work/'state.json'),log_dir=str(work/'hia'),
            encoded_input=[b*65536 for b in canonical(frame(.2))])
        if kind=='wrong-state-content':request['state_content_digest']='0'*64
        if kind=='wrong-state-scope':request['scope']='scope:growth:wrong'
        process=subprocess.run([sys.executable,'-B',bindings['worker_path']],input=json.dumps(request),
            text=True,capture_output=True,check=True,env=env,timeout=30)
        response=json.loads(process.stdout)
        assert not response['ok'] and response['native_calls']==dict(renewal_step=0,lowpass_q24=0,dense_readout=0)
        negatives.append(dict(kind=kind,request=request,response=response))
    # New native computation checks migrated numerical state and old lineage independence.
    sys.path.insert(0,bindings['frozen_repository'])
    from tools.hcsn.stem_cell_20261229.model import Event
    from native_loader import PinnedNative,sha
    from runtime import load_chain
    native=PinnedNative(bindings['native_artifact'],root/'migration-reference-native',bindings['native_sha256'])
    models=load_chain(root,bindings,'scope:growth:explicit-migration',native)
    state=models[0].initial_state()
    for stage,receipt in enumerate(migrated):
        if stage:state=models[stage].migrate(state,models[stage-1])
        raw=receipt['job']['frame']
        state=models[stage].step(Event(**raw['event']),state,raw['metadata']).state
        assert models[stage].state_value(state)==receipt['response']['worker']['state']
    for stage,receipt in ((0,old),(1,old27)):
        original=migrated[stage]['response']
        path=root/'store/states'/f"{original['checkpoint']['state_file_sha256']}.json"
        state=models[stage].load_state(path,expected_digest=original['checkpoint']['state_content_digest'])
        raw=receipt['job']['frame']
        result=models[stage].step(Event(**raw['event']),state,raw['metadata'])
        assert models[stage].state_value(result.state)==receipt['response']['worker']['state']
    native.write_observations()
    report=dict(schema='hepta.hcsn.growth-runtime.migration-checks.v1',passed=True,
        migrated=migrated,retained_old_requests=[old,old27],negatives=negatives,
        successful_events=5,negative_cases=len(negatives),native_reference_calls=native.native_calls,
        production_cutover_claimed=False,shared_scope_copy_is_explicit=True,
        source_model_files_unchanged=all(sha(root/x['weights_path'])==x['weights_file_sha256'] for x in bindings['models']))
    (root/'MIGRATION_CHECKS.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('migrated','retained_old_requests','negatives')},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
