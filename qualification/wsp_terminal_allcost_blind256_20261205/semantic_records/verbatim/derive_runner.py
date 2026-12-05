"""Read-only exact replay of the retained source patch; no model or entropy."""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent


def replay(original, patch):
    source = original.splitlines(keepends=True)
    lines = patch.splitlines(keepends=True)
    assert lines[0].startswith('--- ') and lines[1].startswith('+++ ')
    output, cursor, index = [], 0, 2
    while index < len(lines):
        match = re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n', lines[index])
        assert match, lines[index]
        old_start, old_count, new_start, new_count = match.groups()
        old_start, new_start = int(old_start) - 1, int(new_start) - 1
        old_count = int(old_count or '1')
        new_count = int(new_count or '1')
        assert cursor <= old_start
        output.extend(source[cursor:old_start])
        cursor = old_start
        assert len(output) == new_start
        consumed = produced = 0
        index += 1
        while index < len(lines) and not lines[index].startswith('@@ '):
            line = lines[index]
            assert line[0] in ' +-' and line.endswith('\n')
            if line[0] in ' -':
                assert source[cursor] == line[1:]
                cursor += 1
                consumed += 1
            if line[0] in ' +':
                output.append(line[1:])
                produced += 1
            index += 1
        assert consumed == old_count and produced == new_count
    output.extend(source[cursor:])
    return ''.join(output)


def main():
    original = (ROOT / 'prior_runner.py').read_bytes()
    assert hashlib.sha256(original).hexdigest() == 'eac3d6187bd95caa966900b5df6a54aa8bbeccebc75cbb70af1dabbf60a94500'
    observed = replay(original.decode(), (ROOT / 'RUNNER_DERIVATION.patch').read_text()).encode()
    assert observed == (ROOT / 'runner.py').read_bytes()
    print(json.dumps({'status': 'EXACT_SOURCE_PATCH_REPLAY_PASS',
        'result_sha256': hashlib.sha256(observed).hexdigest(), 'bytes': len(observed),
        'entropy_calls': 0, 'model_calls': 0, 'optimizer_calls': 0}))


if __name__ == '__main__':
    main()
