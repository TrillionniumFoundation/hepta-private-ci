"""Create a distinct feature-export reader from the frozen reference reader."""
import hashlib
import json
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / 'runtime_wsp/reference-law-native'
DEST = HERE / 'reader-stage-v3'
READER = Path('qualification/fit53-fixed-reference-20261204/reader')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_once(value, old, new):
    assert value.count(old) == 1, old[:100]
    return value.replace(old, new)


def main():
    assert not DEST.exists(), 'Never overwrite a previous source preparation'
    shutil.copytree(SOURCE / 'src/mcp/weight_semantic', DEST / 'src/mcp/weight_semantic')
    (DEST / READER / 'src').mkdir(parents=True)
    for p in ['Cargo.toml', 'Cargo.lock', 'src/main.rs', 'src/source_identity.rs']:
        shutil.copyfile(SOURCE / READER / p, DEST / READER / p)
    fixture = Path('qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json')
    shutil.copyfile(SOURCE / fixture, DEST / fixture)
    replay = DEST / 'src/mcp/weight_semantic/policy_reference_replay.rs'
    text = replay.read_text()
    text = replace_once(text, '\tlet graph_sha = reference_graph_sha256(&nodes)?;', '\tlet graph_sha = reference_graph_sha256(&nodes)?;\n\tlet mut feature_engine = Engine::new(program.model.clone(), public.clone(), deadline)?;')
    text = replace_once(text, '\t\t.map(|(index, node)| {\n\t\t\tlet key', '\t\t.map(|(index, node)| {\n\t\t\tlet encoded = feature_engine.encode_prediction(&node.state)?;\n\t\t\tensure!(same_words(&scores(&encoded), &node.before_scores), "feature export score words must equal existing native node scores");\n\t\t\tlet key')
    text = replace_once(text, '\t\t\t"branches":branches}))', '\t\t\t"branches":branches,\n\t\t\t"feature_public_f64_le_hex":words(&encoded.public_features),\n\t\t\t"feature_mass_f64_le_hex":words(&encoded.mass),\n\t\t\t"feature_bank_f64_le_hex":words(&encoded.bank),\n\t\t\t"feature_hidden_f64_le_hex":words(&encoded.hidden),\n\t\t\t"feature_out_f64_le_hex":words(&encoded.out),\n\t\t\t"feature_scores_bit_identical_to_native_node":true}))')
    replay.write_text(text)
    mainfile = DEST / READER / 'src/main.rs'
    text = mainfile.read_text()
    text = replace_once(text, 'request.profile == core::policy_reference::PROFILE', 'request.profile == "hepta.fit53-train64-feature-reader.v1"')
    text = replace_once(text, '\tlet schedules: Vec<_> = request', '\tensure!(request.expected_original_sha256 == "608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937" && request.original_json == request.candidate_json, "feature extraction requires the true training-final checkpoint twice");\n\tlet schedules: Vec<_> = request')
    text = replace_once(text, '"schema":"hepta.fit53-fixed-reference-native-reader.v1"', '"schema":"hepta.fit53-train64-feature-reader.v1"')
    text = replace_once(text, 'output.len() <= 8 * 1024 * 1024', 'output.len() <= 16 * 1024 * 1024')
    mainfile.write_text(text)
    ident = DEST / READER / 'src/source_identity.rs'
    text = replace_once(ident.read_text(), 'hepta.fit53-reference-reader-source.v1', 'hepta.fit53-train64-feature-reader-source.v1')
    ident.write_text(text)
    paths = re.findall(r'\(\s*"([^"]+)",\s*include_bytes!', text)
    assert len(paths) == 14
    h = hashlib.sha256(b'hepta.fit53-train64-feature-reader-source.v1\0')
    pins = []
    for name in paths:
        raw = (DEST / name).read_bytes()
        encoded = name.encode()
        h.update(len(encoded).to_bytes(8, 'little')); h.update(encoded)
        h.update(len(raw).to_bytes(8, 'little')); h.update(raw)
        old = (SOURCE / name).read_bytes()
        pins.append({'path': name, 'bytes': len(raw), 'sha256': digest(raw), 'prior_sha256': digest(old), 'changed': raw != old})
    files = []
    for path in sorted(DEST.rglob('*')):
        if path.is_file():
            raw = path.read_bytes()
            files.append({'path': path.relative_to(DEST).as_posix(), 'bytes': len(raw), 'sha256': digest(raw)})
    result = {'schema': 'hepta.train64.feature-reader-source.v1', 'implementation_sha256': h.hexdigest(), 'compiled_sources': pins, 'all_staged_files': files, 'changed_compiled_sources': [p['path'] for p in pins if p['changed']], 'old_source_tree_modified': False, 'model_calls': 0}
    (HERE / 'SOURCE_IDENTITY_V3.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'status': 'prepared_not_built', 'compiled_sources': len(pins), 'staged_files': len(files), 'implementation_sha256': h.hexdigest(), 'changed': result['changed_compiled_sources']}, sort_keys=True))


if __name__ == '__main__':
    main()
