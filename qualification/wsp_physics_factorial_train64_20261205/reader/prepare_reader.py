"""Make one isolated Physics reader; never overwrite original owner sources."""
import difflib
import hashlib
import json
from pathlib import Path
import re
import shutil
import tarfile

HERE = Path(__file__).resolve().parent
ROOT = Path('/workspace/scratch/119312d02645')
SOURCE = ROOT/'wsp_train64_representation_20261204/reader-stage-v3'
ACTUAL = ROOT/'wsp_train64_representation_20261204/build_evidence_v3'
DEST = HERE/'reader-stage'
READER = Path('qualification/fit53-fixed-reference-20261204/reader')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def once(text, old, new):
    old, new = old.replace('\t','    '), new.replace('\t','    ')
    assert text.count(old) == 1, old[:120]
    return text.replace(old,new)


def main():
    assert not DEST.exists(), 'No source preparation may overwrite a prior attempt'
    before = {p.relative_to(SOURCE).as_posix():sha(p.read_bytes())
              for p in SOURCE.rglob('*') if p.is_file()}
    shutil.copytree(SOURCE/'src/mcp/weight_semantic', DEST/'src/mcp/weight_semantic')
    (DEST/READER/'src').mkdir(parents=True)
    for name in ('Cargo.toml','Cargo.lock','src/source_identity.rs'):
        shutil.copyfile(SOURCE/READER/name,DEST/READER/name)
    # The local stage directory is pre-cargo-fmt. Recover the exact 14 compiled
    # source bytes from the successful build, never label the old preparation
    # digest as the implementation that produced the retained feature rows.
    receipt = json.loads((ACTUAL/'BUILD_RESULT.json').read_bytes())
    prior_identity = receipt['source_identity']
    assert receipt['status'] == 'PASS'
    assert prior_identity['implementation_sha256'] == '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1'
    expected = {x['path']:x for x in prior_identity['files']}
    prior_actual = {}
    with tarfile.open(ACTUAL/'FORMATTED_SOURCE.tar.gz','r:gz') as archive:
        members = archive.getmembers()
        assert {x.name for x in members} == set(expected)
        for member in members:
            assert member.isfile() and not member.issym() and '..' not in Path(member.name).parts
            data = archive.extractfile(member).read()
            assert sha(data) == expected[member.name]['sha256'] and len(data) == expected[member.name]['bytes']
            (DEST/member.name).write_bytes(data)
            prior_actual[member.name] = data
    fixture = Path('qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json')
    shutil.copyfile(SOURCE/fixture,DEST/fixture)
    shutil.copyfile(HERE/'physics_menu.json',DEST/READER/'physics_menu.json')
    (DEST/READER/'physics_inputs').mkdir()
    shutil.copyfile(HERE/'inputs/TRAINED_MODEL.json',DEST/READER/'physics_inputs/original.json')
    shutil.copyfile(HERE/'proposals/LR.json',DEST/READER/'physics_inputs/LR.json')
    shutil.copyfile(HERE/'main.rs',DEST/READER/'src/main.rs')
    shutil.copyfile(HERE/'policy_physics.rs',DEST/'src/mcp/weight_semantic/policy_physics.rs')
    policy = DEST/'src/mcp/weight_semantic/policy.rs'
    text = policy.read_text()
    text = once(text,'pub use reference_replay::{compare_reference, replay_reference_network};',
        'pub use reference_replay::{compare_reference, replay_reference_network};\n'
        '#[path = "policy_physics.rs"]\nmod physics;\n'
        'pub use physics::{admit_physics, admit_physics_schedule_pair, compare_physics, replay_physics, PHYSICS_PROFILE};')
    text = once(text,'\tNetwork(Box<Checkpoint>),','\tNetwork(Box<Checkpoint>),\n\tPhysics(Box<Checkpoint>),')
    text = once(text,'\tNetwork(Box<Engine>),','\tNetwork(Box<Engine>),\n\tPhysics(Box<Engine>),')
    text = once(text,'\tlet mut engine = Engine::new(program.model.clone(), public.clone(), deadline)?;',
        '\tensure!(!matches!(program.candidate, Candidate::Physics(_)) || reference.is_some(),\n'
        '\t\t"physical research program requires separately fixed environment");\n'
        '\tlet mut engine = Engine::new(program.model.clone(), public.clone(), deadline)?;')
    text = once(text,'(normalized_requested && matches!(program.candidate, Candidate::Network(_))),',
        '(normalized_requested && matches!(program.candidate, Candidate::Network(_) | Candidate::Physics(_))),')
    text = once(text,'\t\tCandidate::ConfidenceGauge(head) => Evaluator::ConfidenceGauge(head.clone()),',
        '\t\tCandidate::Physics(candidate) => Evaluator::Physics(Box::new(Engine::new(\n'
        '\t\t\t(**candidate).clone(), public, deadline,\n\t\t)?)),\n'
        '\t\tCandidate::ConfidenceGauge(head) => Evaluator::ConfidenceGauge(head.clone()),')
    text = once(text,'\t\t\tEvaluator::ConfidenceGauge(head) => {',
        '\t\t\tEvaluator::Physics(engine) => {\n'
        '\t\t\t\tlet after = engine.encode_prediction(&state)?;\n'
        '\t\t\t\tensure!(same_words(&before.public_features, &after.public_features),\n'
        '\t\t\t\t\t"physical program changes public input words");\n'
        '\t\t\t\t(scores(&after), None)\n\t\t\t}\n'
        '\t\t\tEvaluator::ConfidenceGauge(head) => {')
    policy.write_text(text)
    identity = DEST/READER/'src/source_identity.rs'
    text = identity.read_text()
    text = once(text,'hepta.fit53-train64-feature-reader-source.v1',
                      'hepta.fit53-physics-factorial-reader-source.v1')
    text = once(text,'const SOURCES: &[(&str, &[u8])] = &[',
        'const SOURCES: &[(&str, &[u8])] = &[\n'
        '\t("src/mcp/weight_semantic/policy_physics.rs",\n'
        '\t include_bytes!("../../../../src/mcp/weight_semantic/policy_physics.rs")),\n'
        '\t("qualification/fit53-fixed-reference-20261204/reader/physics_menu.json",\n'
        '\t include_bytes!("../physics_menu.json")),')
    identity.write_text(text)
    paths = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!',text)
    assert len(paths) == 16
    digest = hashlib.sha256(b'hepta.fit53-physics-factorial-reader-source.v1\0')
    files = []
    patches = []
    for name in paths:
        raw = (DEST/name).read_bytes(); encoded = name.encode()
        digest.update(len(encoded).to_bytes(8,'little'));digest.update(encoded)
        digest.update(len(raw).to_bytes(8,'little'));digest.update(raw)
        prior = prior_actual.get(name,b'')
        files.append({'path':name,'bytes':len(raw),'sha256':sha(raw),
                      'prior_sha256':sha(prior) if prior else None,'changed':raw!=prior})
        if raw != prior:
            patches.extend(difflib.unified_diff(prior.decode().splitlines(True),raw.decode().splitlines(True),
                                               fromfile='prior/'+name,tofile='physics/'+name))
    after = {p.relative_to(SOURCE).as_posix():sha(p.read_bytes())
             for p in SOURCE.rglob('*') if p.is_file()}
    assert before == after, 'Original source tree must stay immutable'
    result = {'status':'PREPARED_NOT_BUILT','schema':'hepta.physics-reader-source-preparation.v1',
              'implementation_sha256':digest.hexdigest(),'compiled_sources':files,
              'all_staged_files':[{'path':p.relative_to(DEST).as_posix(),'bytes':p.stat().st_size,
                                  'sha256':sha(p.read_bytes())} for p in sorted(DEST.rglob('*')) if p.is_file()],
              'original_source_tree_unchanged':True,'prior_source_manifest':before,
              'prior_compiled_implementation_sha256':prior_identity['implementation_sha256'],
              'prior_actual_source_archive_sha256':sha((ACTUAL/'FORMATTED_SOURCE.tar.gz').read_bytes()),
              'model_calls':0,'native_owner_modified':False}
    with (HERE/'SOURCE_PREPARATION.json').open('x') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    with (HERE/'reader_changes.patch').open('x') as f:f.writelines(patches)
    print(json.dumps({'status':result['status'],'implementation_sha256':digest.hexdigest(),
                      'compiled_sources':len(paths),'changed':[x['path'] for x in files if x['changed']]}))


if __name__ == '__main__':
    main()
