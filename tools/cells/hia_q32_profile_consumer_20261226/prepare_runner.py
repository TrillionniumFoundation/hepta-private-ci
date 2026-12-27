"""Build a research transport overlay; production crate blobs remain exact."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

REVISION = 'fb4f2d505a8c58edb96bdec8c684ca86bce675c2'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    package = Path(__file__).parent
    base = args.repo / 'tools/cells/generator_v3_hia_qualification_20261226'
    pins = json.loads((package / 'BASE_PINS.json').read_text())
    for pin in pins['files']:
        assert hashlib.sha256((base / pin['path']).read_bytes()).hexdigest() == pin['sha256']
    subprocess.run([sys.executable, '-B', str(base / 'prepare_workspace.py'), '--repo', str(args.repo),
                    '--revision', REVISION, '--destination', str(args.destination)], check=True)
    shutil.copyfile(base / 'evidence/Cargo.lock', args.destination / 'Cargo.lock')
    target = args.destination / 'runner/src/main.rs'
    source = target.read_text()
    source = source.replace('mod dto;', 'mod dto;\nmod submitted;', 1)
    source = source.replace('if arguments.len() != 2 {', 'if !(2..=3).contains(&arguments.len()) {', 1)
    source = source.replace('INPUT_JSON NEW_OUTPUT_JSON', 'INPUT_JSON NEW_OUTPUT_JSON [SUBMITTED_JSON]', 1)
    insertion = '''    let submitted_verification = if arguments.len() == 3 {
        let raw = std::fs::read(&arguments[2])?;
        if raw.len() > 1024 * 1024 { return Err("submitted input exceeds limit".into()); }
        let observed: Value = serde_json::from_slice(&raw)?;
        let supplied = dto::array(&observed, "cases")?;
        if supplied.len() != cases.len() { return Err("submitted count differs".into()); }
        let checked = cases.iter().zip(supplied).map(|(case, value)| submitted::verify(case, value))
            .collect::<Result<Vec<_>, _>>()?;
        json!({"input_sha256":Digest32::of_bytes(&raw).to_string(), "cases":checked})
    } else { Value::Null };
'''
    marker = '    let executable = std::fs::read(std::env::current_exe()?)?;'
    assert source.count(marker) == 1
    source = source.replace(marker, insertion + marker, 1)
    source = source.replace('"actual_rust_generator_invoked": true,',
                            '"actual_rust_generator_invoked": true, "submitted_verification": submitted_verification,', 1)
    target.write_text(source)
    shutil.copyfile(package / 'submitted.rs', target.parent / 'submitted.rs')
    print(json.dumps({'production_revision': REVISION, 'production_source_modified': False,
                      'transport_overlay': ['runner/src/main.rs', 'runner/src/submitted.rs']}))


if __name__ == '__main__':
    main()
