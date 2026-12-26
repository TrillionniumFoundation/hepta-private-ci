"""Read original immutable Git trees; never run workflow, Cargo or build code."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import types

ROOT = Path('/tmp/hepta-owner-7b43-3a1d')
OUT = Path('/tmp/hepta-owner-ci-7b43-3a1d')
BASE = '7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4'
TREE = '73a8a10b1372b98b2799fbb732991c108b820641'
PATHS = [
    'codex-rs/hepta-memory/src/lib.rs',
    'codex-rs/hepta-memory/src/shared_experience.rs',
    'codex-rs/hepta-memory/src/shared_experience_readback.rs',
    'codex-rs/hepta-memory/src/shared_experience_readback_tests.rs',
]


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT)


def module(path, name):
    data = git('show', BASE + ':' + path)
    target = OUT / 'source' / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    result = types.ModuleType(name)
    result.__file__ = str(target)
    sys.modules[name] = result
    exec(compile(data, str(target), 'exec'), result.__dict__)
    return result


assert git('rev-parse', 'HEAD').decode().strip() == BASE
assert git('write-tree').decode().strip() == TREE
scope = module('scripts/hepta_ci_scope.py', 'readonly_ci_scope')
deps = module('scripts/hepta_ci_dependencies.py', 'readonly_ci_dependencies')
started = time.monotonic()
before = deps.graph(ROOT, BASE)
after = deps.graph(ROOT, TREE)
selected = deps.select_packages(PATHS, before, after)
result = {
    'base_commit': BASE,
    'candidate_tree': TREE,
    'candidate_commit_created': False,
    'paths': PATHS,
    'scope': scope.select(PATHS),
    'dependency_plan': selected,
    'shards': [
        {**deps.execution_shard(selected, i, 4),
         'would_execute': deps.execution_command({**selected, 'packages': deps.execution_shard(selected, i, 4)['packages']}, 'test')}
        for i in range(4)
    ],
    'graph_counts': {'before_owners': len(before.owners), 'after_owners': len(after.owners), 'before_opaque': len(before.opaque_input_consumers), 'after_opaque': len(after.opaque_input_consumers)},
    'elapsed_seconds': time.monotonic() - started,
    'native_commands_executed': False,
    'qualification_receipt': False,
}
(OUT / 'four_file_plan.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
print(json.dumps({'elapsed_seconds': result['elapsed_seconds'], 'scope': result['scope'], 'full_workspace': selected['full_workspace'], 'selected_packages': len(selected['packages']), 'memory_selected': 'codex-hepta-memory' in selected['packages'], 'shard_counts': [len(s['packages']) for s in result['shards']], 'plan_sha256': hashlib.sha256((OUT / 'four_file_plan.json').read_bytes()).hexdigest()}))
