"""Build v3 against all three unchanged canonical crates and frozen v2 ports."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--canonical-build', type=Path, required=True)
    args = ap.parse_args()
    build = args.canonical_build
    original = json.loads((build / 'BUILD_RECEIPT.json').read_text())
    manifest = json.loads((build / 'canonical_sources.json').read_text())
    for record in manifest['files']:
        require(sha(build / record['path']) == record['sha256'], 'canonical source changed: ' + record['path'])
    source = Path(__file__).resolve().parent
    frozen = {'control.rs': '7dc81392b9881f598275addbc73c69cd04a9415caac518faf01286eed95115b2',
              'process_driver.rs': 'd7c1e972a18b09aaab5104bd94a7bce2daba035a767ed6b6247cab51be285e00'}
    for name, expected in frozen.items():
        require(sha(source.parent / 'v2' / name) == expected, 'frozen v2 source changed: ' + name)
    executable = build / 'hcsn_cell_owner_v3'
    command = ['/home/alex/.cargo/bin/rustc', '--edition=2024', '-O', str(source / 'main.rs'),
               '-L', 'dependency=' + str(build / 'target/debug/deps'), '-o', str(executable)]
    names = ('codex_hepta_neuron', 'codex_hepta_infer_core', 'codex_hepta_types', 'serde_json')
    for name in names:
        command.extend(['--extern', name + '=' + original['dependencies'][name]])
    result = subprocess.run(command, text=True, capture_output=True)
    (build / 'cell_owner_v3_build.stdout').write_text(result.stdout)
    (build / 'cell_owner_v3_build.stderr').write_text(result.stderr)
    require(result.returncode == 0, result.stderr)
    receipt = dict(schema='hcsn.cell-owner-lifecycle-build.v3', canonical_source_commit=original['source_commit'],
                   canonical_sources_modified=False, canonical_files=len(manifest['files']),
                   executable=str(executable), executable_sha256=sha(executable), reused_frozen_v2=frozen,
                   authored_sources={p.name: sha(p) for p in sorted(source.iterdir()) if p.is_file()},
                   linked_libraries={name: sha(Path(original['dependencies'][name])) for name in names})
    (build / 'CELL_OWNER_V3_BUILD.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
