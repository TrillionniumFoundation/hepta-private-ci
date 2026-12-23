"""New a16 full original admission, kept separate from every inherited math type."""
from pathlib import Path

from a16_sources import A16_SHA, digest, need, parse, read_file, sha
from a16_law_types import canonical
from a16_evidence import (STAGES, CheckpointBinding, BatchBinding, ProposalArtifactBinding)
from a16_process import CONTROL_SHA, verify_process_records

EXTERNAL = ('config','build','control_source','control_summary','audit_process','gate_process',
            'audit_stdout','audit_stderr','gate_stdout','gate_stderr')
SPEC_KEYS = {'schema','mode','archive','audit_root','audit_terminal','audit_manifest',*EXTERNAL}
INITIAL_SHA = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
BASE_SHA = 'd82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348'


def item(value, cap, path):
    wanted = {'bytes','sha256','path'} if path else {'bytes','sha256'}
    need(type(value) is dict and set(value) == wanted and type(value['bytes']) is int
         and 0 <= value['bytes'] <= cap and digest(value['sha256']), 'Exact externally pinned file descriptor')
    if path:
        name = value['path']
        need(type(name) is str and 0 < len(name) <= 4096
             and Path(name).is_absolute() and str(Path(name)) == name
             and Path(name).resolve() == Path(name), 'Canonical original copy path')
    return value


def validate_specification(spec):
    need(type(spec) is dict and set(spec) == SPEC_KEYS
         and spec['schema'] == 'a16-proposal-portfolio-inputs-v1'
         and spec['mode'] in ('qualify-only','capability-train'), 'Explicit new input schema and mode')
    item(spec['archive'],98041856,True)
    need(spec['archive']['bytes'] > 0, 'Complete nonempty original ZIP')
    need(type(spec['audit_root']) is str and Path(spec['audit_root']).is_absolute()
         and str(Path(spec['audit_root'])) == spec['audit_root']
         and Path(spec['audit_root']).resolve() == Path(spec['audit_root'])
         and Path(spec['audit_root']).is_dir(), 'Canonical complete original a16 audit directory')
    item(spec['audit_terminal'],4*1024**2,False)
    item(spec['audit_manifest'],1024**2,False)
    for name in EXTERNAL:
        item(spec[name],1024**2 if name.endswith(('stdout','stderr')) else 262144,True)
    need(spec['control_source']['sha256'] == CONTROL_SHA and spec['control_source']['bytes'] == 4391,
         'Actual original once-controller, not an invented process schema')
    paths = [spec['archive']['path']]+[spec[name]['path'] for name in EXTERNAL]
    need(len(paths) == len(set(paths)), 'Distinct original file roles; no aliases')
    return spec


def specification(path, expected_sha256):
    need(digest(expected_sha256), 'External input specification SHA')
    raw, identity = read_file(path,65536)
    need(identity['sha256'] == expected_sha256, 'Complete original input specification')
    spec = validate_specification(parse(raw))
    need(str(Path(path).absolute()) not in [spec['archive']['path']]+[spec[n]['path'] for n in EXTERNAL],
         'Specification is distinct from all original file roles')
    return spec,raw,identity


def audit_gate(spec, modules, original_exit):
    need(type(original_exit) is int and original_exit == 0, 'Actual original audit exit, not a synthetic pass')
    return modules['audit_proposal_gate'].verify(spec['audit_root'],A16_SHA,spec['archive']['sha256'],original_exit)


def opened(session, name, path, wanted, cap):
    raw, identity = read_file(path,cap)
    session['originals'][name] = dict(path=str(Path(path).absolute()),identity=identity,cap=cap,raw=raw)
    need({k:identity[k] for k in ('bytes','sha256')} == wanted, 'Every complete externally pinned original word')
    return raw


def bind_checkpoints(bundle, terminal, config, modules, output):
    schedule = terminal['schedule']
    rows = schedule['checkpoints']
    need(type(rows) is list and len(rows) in (1,3,5), 'Full new checkpoint schedule')
    stages = STAGES[:len(rows)]
    expected = {f'checkpoints/{stage}{suffix}' for stage in stages
                for suffix in ('.f32le','.layout.json')}
    need({name for name in bundle.files if name.startswith('checkpoints/')} == expected,
         'Exactly every complete original checkpoint and layout, including unselected candidates')
    checkpoints = []
    for i,stage in enumerate(stages):
        name = 'checkpoints/'+stage
        raw = bundle.read(name+'.f32le',4*827147)
        layout_raw = bundle.read(name+'.layout.json',65536)
        checked = modules['audit_state'].verify_checkpoint(raw,parse(layout_raw),'phase_trainable')
        need(canonical(checked) == canonical(rows[i]), 'Every checkpoint field matches the prior complete audit')
        if i == 0:
            need(checked['whole_sha256'] == config['expected_initial_sha256'] == INITIAL_SHA
                 and checked['base_sha256'] == config['expected_base_sha256'] == BASE_SHA,
                 'Immutable initial whole/base seals, not synthetic checkpoint metadata')
        parent = None if i == 0 else checkpoints[0].whole_sha256
        if i == 3:
            parent = schedule['supervised_selection']['selected_checkpoint_sha256']
        if i == 4:
            parent = checkpoints[3].whole_sha256
        checkpoints.append(CheckpointBinding(stage,checked['whole_sha256'],len(raw),sha(layout_raw),
                            canonical(checked),parent,i == 4))
        output.write('original/'+name+'.f32le',raw,4*827147)
        output.write('original/'+name+'.layout.json',layout_raw,65536)
    return tuple(checkpoints)


def bind_batches(bundle, terminal, checkpoints, output):
    schedule = terminal['schedule']
    need(type(schedule['batches']) is list and len(schedule['batches']) == len(checkpoints),
         'All same-version original actual batches')
    batches = []
    for cp,row in zip(checkpoints,schedule['batches']):
        prefix = 'actual/'+cp.stage
        raw = bundle.read('evaluations/'+cp.stage+'.json',65536)
        need(canonical(parse(raw)) == canonical(row['actual']), 'Saved complete actual-evaluation metadata')
        batches.append(BatchBinding(prefix,cp.whole_sha256,canonical(row['actual']),canonical(row['independent'])))
        output.write('original/evaluations/'+cp.stage+'.json',raw,65536)
        for i,identity in enumerate(row['independent']['tree_json_identities']):
            name = prefix+'/tree_%02d.json' % i
            need(bundle.files[name] == dict(name=name,**identity), 'All ordered original tree identities')
    expected = {batch.prefix+'/tree_%02d.json' % i for batch in batches for i in range(8)}
    need({name for name in bundle.files if name.startswith('actual/') and name.rsplit('/',1)[-1].startswith('tree_')}
         == expected, 'No missing, extra or renamed original actual tree')
    if len(checkpoints) >= 3:
        for stage in (('supervised','joint') if len(checkpoints) == 5 else ('supervised',)):
            raw = bundle.read('selection/'+stage+'.json',65536)
            need(canonical(parse(raw)) == canonical(schedule[stage+'_selection']),
                 'Original selection metadata is preserved, not newly selected')
            output.write('original/selection/'+stage+'.json',raw,65536)
    return tuple(batches)


def admit_proposal_originals(spec, spec_sha, context, output, session):
    modules = context['modules']
    session.update(spec=spec,originals={},raws={},bundle=None)
    raws = session['raws']
    for name in EXTERNAL:
        cap = 1024**2 if name.endswith(('stdout','stderr')) else 262144
        raws[name] = opened(session,name,spec[name]['path'],
                            {k:spec[name][k] for k in ('bytes','sha256')},cap)
        output.write('original/external/'+name+'.raw',raws[name],cap)
    for key,name,cap in (('audit_terminal','TERMINAL.private.json',4*1024**2),
                         ('audit_manifest','OUTPUT_MANIFEST.json',1024**2)):
        raws[key] = opened(session,key,Path(spec['audit_root'])/name,spec[key],cap)
        output.write('original/a16_audit/'+name,raws[key],cap)
    terminal = parse(raws['audit_terminal'])
    original_exit = parse(raws['audit_process'])['exit_code']
    session['original_audit_exit'] = original_exit
    gate = audit_gate(spec,modules,original_exit)
    session['a16_gate_before'] = gate
    output.json('ORIGINAL_A16_GATE_BEFORE.json',gate,65536)
    reader_raw = context['words']['auditor/SOURCE_MANIFEST.json']
    process_binding = verify_process_records(raws,spec,terminal,gate,
        dict(bytes=len(reader_raw),sha256=sha(reader_raw)))
    output.json('ORIGINAL_PROCESS_BINDING.json',process_binding,65536)
    for name in ('config','build'):
        old = opened(session,'audit_copy_'+name,Path(spec['audit_root'])/'original'/(name.upper()+'.private.json'),
                     {k:spec[name][k] for k in ('bytes','sha256')},262144)
        need(old == raws[name], 'External config/build equals the originals actually checked by a16')
    bundle = modules['audit_bundle'].Bundle(spec['archive']['path'],spec['archive']['sha256'])
    session['bundle'] = bundle
    need(bundle.before[4] == spec['archive']['bytes'], 'Complete original archive byte length')
    report = bundle.complete_manifest()
    config, source = modules['audit_proposal_bindings'].bind_sources(bundle,raws['config'],raws['build'],
        spec['build']['sha256'],A16_SHA)
    need(config['mode'] == terminal['mode'] == spec['mode'] and config['arm'] == 'phase_trainable'
         and canonical(source) == canonical(terminal['source_binding'])
         and terminal['original_archive'] == {k:spec['archive'][k] for k in ('bytes','sha256')},
         'Same fully audited original source/configuration and archive')
    checkpoints = bind_checkpoints(bundle,terminal,config,modules,output)
    batches = bind_batches(bundle,terminal,checkpoints,output)
    binding = ProposalArtifactBinding(context['source_manifest_sha256'],spec_sha,
        spec['archive']['sha256'],spec['archive']['bytes'],raws['audit_terminal'],
        spec['audit_manifest']['sha256'],canonical(gate),sha(raws['audit_process']),
        sha(raws['config']),sha(raws['build']),checkpoints,batches)
    session.update(binding=binding,config=config,source_binding=source,archive_report=report)
    output.json('ARTIFACT_BINDING.private.json',binding.to_private_record(),1024**2)
    output.json('ORIGINAL_IDENTITIES_BEFORE.json',
                {k:v['identity'] for k,v in session['originals'].items()},262144)
    need(not any(name.startswith('objects/') or name.startswith('eval_') for name in bundle.read_names),
         'Postprocessor never semantically opens bank/evaluation/media objects')
    return binding


def recheck_originals(session, context, output):
    errors, checked = [], {}
    for name,row in session.get('originals',{}).items():
        try:
            raw, identity = read_file(row['path'],row['cap'])
            need(identity == row['identity'] and raw == row['raw'], 'Complete original words unchanged')
            checked[name] = identity
        except BaseException as error:
            errors.append(error)
    output.json('ORIGINAL_IDENTITIES_AFTER.json',checked,262144)
    bundle = session.get('bundle')
    archive_checked = False
    if bundle is not None:
        try:
            need(not any(name.startswith('objects/') or name.startswith('eval_') for name in bundle.read_names),
                 'No semantic bank/evaluation/media reads')
            bundle.close_checked()
            archive_checked = True
        except BaseException as error:
            errors.append(error)
            try:
                bundle.close()
            except BaseException as close_error:
                errors.append(close_error)
    gate_checked = False
    if 'a16_gate_before' in session:
        try:
            after = audit_gate(session['spec'],context['modules'],session['original_audit_exit'])
            need(after == session['a16_gate_before'], 'Entire original audit directory and gate unchanged')
            output.json('ORIGINAL_A16_GATE_AFTER.json',after,65536)
            gate_checked = True
        except BaseException as error:
            errors.append(error)
    if errors:
        raise BaseExceptionGroup('All final original-input identity failures',errors)
    need(bool(checked) and archive_checked and gate_checked, 'Complete successful original postcheck coverage')
    return dict(all_opened_original_words_unchanged=True,complete_original_gate_rechecked=True,
        whole_original_archive_rehashed=True,natural_bank_or_media_semantically_read=False,
        checked_original_file_count=len(checked))
