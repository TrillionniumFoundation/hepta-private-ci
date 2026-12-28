"""Original failed history is immutable input, never a synthetic completion."""
from pathlib import Path
import sys
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R
from h2_saved_admission import binding as original_binding
from h2_saved_plan import read_plan as original_read_plan


def expected_binding(source_sha):
    return {'schema':R.NEW_SCHEMA['binding'],'reader_source_manifest_sha256':source_sha,
        'authorization':'root-authorized-saved-data-recovery-only-no-scientific-replay',
        'host':'rog','source_root':R.SOURCE_ROOT,'output_root':R.OUTPUT_ROOT,
        'original_reader_source':R.OLD_SOURCE_ROOT,'original_reader_source_manifest_sha256':R.OLD_SOURCE_SHA,
        'original_binding_path':R.OLD_BINDING_PATH,'original_binding_sha256':R.OLD_BINDING_SHA,
        'original_plan':dict(R.PLAN_PIN,path=R.PLAN_PATH),'math_root':C.MATH_ROOT,
        'run_identity':C.RUN_ID,'index':C.INDEX_PIN,'reused_tasks':list(R.REUSED_IDS),
        'new_consumer_tasks':list(R.FRESH_IDS),'interrupted_original_job':R.INTERRUPTED_JOB,
        'original_terminal_outcome_remains':'unknown','resource_gate':R.RESOURCE_GATE,
        'resources':R.RESOURCE,'max_parallel':1,'automatic_retry':False,
        'original_job_restart_authorized':False,'new_scientific_calls_authorized':False}


def binding(path,sha,source_sha):
    raw=io.read(path,1<<20);io.require(io.pin(raw)['sha256']==sha,'exact new root authorization bytes')
    b=io.decode(raw,1<<20)
    io.require(io.exact(b,expected_binding(source_sha)),
        'explicit new profile/host/resources/lineage; no silent substitution')
    return b


def plan(source_root):
    old=original_binding(R.OLD_BINDING_PATH,R.OLD_BINDING_SHA,R.OLD_SOURCE_SHA)
    raw=io.read(R.PLAN_PATH,C.PLAN_CAP,R.PLAN_PIN)
    io.require(raw==io.read(Path(source_root)/'provenance/PLAN.original.json',C.PLAN_CAP,R.PLAN_PIN),
        'all actual original PLAN bytes retained, not regenerated')
    p,index=original_read_plan(R.PLAN_PATH,R.PLAN_PIN['sha256'],old,R.OLD_SOURCE_SHA)
    io.require(tuple(t['id'] for t in p['tasks'])==R.ALL_IDS and len(p['tasks'])==160,
        'same complete 72/87/1 fixed plan and original order')
    return p,index


def history(source_root):
    root=Path(source_root)
    mf=io.read_json(root/'metadata/HISTORICAL_ORIGINALS.json',1<<20)
    for name,p in sorted(mf['files'].items()):io.relative(name);io.read(root/name,C.FILE_CAP,p)
    d=root/'provenance/CAS30_SERVICE'
    req=io.read_json(d/'NORMAL_REQUEST.original.json',1<<20)
    start=io.tool_object(io.read(d/'NORMAL_START.original.json',1<<20))
    status=io.tool_object(io.read(d/'STATUS_OBSERVATION_0012.original.json',1<<20))
    io.require(start['job']['id']==status['job_id']==R.INTERRUPTED_JOB
        and req['idempotency_key']==R.INTERRUPTED_KEY,'preserved exact original interrupted request/job')
    for key in ('args','cwd','executable','host','idempotency_key'):
        io.require(io.exact(start['job'][key],req[key]),'original CAS30 actual request/start '+key)
    io.require(status['state']=='finalizing' and status['outcome']=='unknown'
        and status['status_authoritative'] is False and status['terminal_publication_confirmed'] is False
        and status['automatic_retry'] is False,'do not relabel original UNKNOWN as failed/succeeded/unexecuted')
    return {'old_job_id':R.INTERRUPTED_JOB,'old_request_key':R.INTERRUPTED_KEY,
        'runtime_status_original':status,'historical_originals':mf['files'],
        'systemd_oomd_journal_is_diagnosis_not_terminal_receipt':True,
        'new_profile_does_not_claim_original_memorymax_was_exceeded':True,
        'old_originals_modified':False,'original_job_restarted':False}


def original_controls(source_root,writer,*,numpy_required,full_source):
    from h2_saved_runner import producer_source
    p=Path(source_root)/'vendor/r1/provenance/actual';math=Path(C.MATH_ROOT)
    controls={}
    for real,saved in (('PROCESS.json','MATH_PROCESS.original.json'),('RESULT.json','MATH_RESULT.original.json')):
        raw=io.read(math/real,C.FILE_CAP)
        io.require(raw==io.read(p/saved,C.FILE_CAP),'same actual original mathematical '+real)
        controls[real]=io.pin(raw)
    before=io.read(math/'SOURCE_BEFORE.json',C.SOURCE_CAP)
    io.require(before==io.read(math/'SOURCE_AFTER.json',C.SOURCE_CAP),'unchanged original mathematical source')
    source=io.decode(before,C.SOURCE_CAP)
    io.require(source['manifest_sha256']==C.PRODUCER_SHA,'same original mathematical source identity')
    if full_source:
        live=producer_source(C.OLD_SOURCE)
        io.require(io.exact(live,source),'all original producer source bytes still identical')
        writer.json('PRODUCER_SOURCE_BEFORE.json',live)
    envraw=io.read(math/'ENVIRONMENT.json',C.FILE_CAP);env=io.decode(envraw,C.FILE_CAP)
    analysis=None
    if numpy_required:
        import numpy as np
        io.require(np.__version__==env['lock']['numpy_version'],'original inert NumPy dtype/NPZ ABI')
        analysis={'version':np.__version__,'file':str(Path(np.__file__).resolve())}
    else:
        io.require('numpy' not in sys.modules,'byte-only recovery does not import NumPy')
    writer.json('SAVED_INPUT_ADMISSION.json',{'controls':controls,'source_before':source,
        'environment':io.pin(envraw),'analysis_numpy':analysis,'original_math_passed':True,
        'original_outer_passed':False,'read_only_numpy_uses':'dtype/shape/NPZ only' if numpy_required else None,
        'new_model_native_target_fd_ce_calls':0})
    return source
