"""Text comparison and copied lexical rule only; never imports Hepta."""
from collections import Counter
from pathlib import Path
import ast
import difflib
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'pairwise_profile_r1'
OPCODE = r'[A-Za-z_][A-Za-z_0-9.]{0,127}'
INSTRUCTION = re.compile(rf'([^=]+)\s*=\s*({OPCODE})\(([^()]*)\)(?:\s+(.*))?')
BARE = re.compile(rf'({OPCODE})\(([^()]*)\)(?:\s+(.*))?')
CHECKS = []


def need(ok, label):
    if not ok:
        raise AssertionError(label)
    CHECKS.append(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def instructions(source):
    for number, line in enumerate(source.splitlines(), 1):
        if line.startswith('  ') and not line.strip().startswith(('jump ', 'branch ', 'ret(', 'trap(')):
            yield number, line.strip()


def main():
    filename = 'hia_binary64_gaussian_pairwise_reference.hepta'
    before = (OLD / filename).read_bytes()
    after = (ROOT / filename).read_bytes()
    need(sha(before) == '23044f6892a52839f698a848b07a6e490e63433667003d37b284b381a537c1f5', 'fixed R1 source')
    need(sha(after) == 'a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510', 'fixed R2 source')
    left = before.decode('ascii').splitlines(keepends=True)
    right = after.decode('ascii').splitlines(keepends=True)
    need(len(left) == len(right), 'same line count')
    changed = []
    kinds = Counter()
    for n, (a, b) in enumerate(zip(left, right), 1):
        if a == b:
            continue
        if n == 1:
            need(a.replace('gaussian_fixed_pairwise_r1', 'gaussian_fixed_pairwise_r2') == b, 'only module revision at header')
            continue
        m = INSTRUCTION.fullmatch(b.strip())
        need(b == '  _ = ' + a[2:] and a.startswith('  ') and BARE.fullmatch(a.strip()) is not None and m is not None and m[1].strip() == '_', 'empty-output spelling only at line ' + str(n))
        changed.append(n)
        kinds[m[2]] += 1
    need(len(changed) == 60 and len(after) - len(before) == 240, '60 four-byte assignment prefixes')
    failures = [n for n, line in instructions(before.decode()) if INSTRUCTION.fullmatch(line) is None]
    need(failures == changed and failures[0] == 518, 'all 60 lexical misses corrected, first at original line 518')
    need(all(INSTRUCTION.fullmatch(line) is not None for _, line in instructions(after.decode())), 'every R2 instruction matches copied original spelling rule')
    functions = lambda text: {m[1]: m[0] for m in re.finditer(r'^fn (\w+)\(.*?^end\n', text, re.M | re.S)}
    old_functions, new_functions = functions(before.decode()), functions(after.decode())
    need(set(old_functions) == set(new_functions) and len(new_functions) == 16, 'same 16 functions')
    need(old_functions['gp_div_normal'] == new_functions['gp_div_normal'], 'R1 division and minimum-normal RNE edge byte-identical')
    old_bound = json.loads((OLD / 'STATIC_STEP_BOUND.json').read_text())
    bound = json.loads((ROOT / 'STATIC_STEP_BOUND.json').read_text())
    for key in ['functions', 'blocks', 'instructions_and_terminators', 'bounds', 'inventory']:
        need(old_bound[key] == bound[key], 'unchanged source arithmetic: ' + key)
    need((bound['functions'], bound['blocks'], bound['instructions_and_terminators']) == (16, 147, 1159), 'graph 16 / 147 / 1159')
    need((bound['bounds']['seed'], bound['bounds']['step']) == (2606801, 7328998), 'seed and step bounds unchanged')
    expected = (OLD / 'generate_reference.py').read_text().replace("prefix = '' if typ is None else value + ':' + typ + ' = '", "prefix = '_ = ' if typ is None else value + ':' + typ + ' = '").replace('gaussian_fixed_pairwise_r1', 'gaussian_fixed_pairwise_r2').replace('source-materialization.r1', 'source-materialization.r2')
    need(expected == (ROOT / 'generate_reference.py').read_text(), 'one renderer behavior change plus revision labels')
    for name in ['hia_binary64_gaussian_pairwise.py', 'hia_binary64_profile_dispatch.py', 'pack_model.py']:
        expected = (OLD / name).read_text().replace('gaussian33-pairwise-rne-r1', 'gaussian33-pairwise-rne-r2').replace('gaussian33-pairwise-r1', 'gaussian33-pairwise-r2').replace('authored R1', 'authored R2').replace(sha(before), sha(after))
        need(expected == (ROOT / name).read_text(), 'only profile identity and source hash: ' + name)
    for name in ['ORIGINAL_R50_SCALAR_REFERENCE.hepta', 'ORIGINAL_BINARY64_DISPATCH.py', 'ORIGINAL_GEMM_PROFILE.py']:
        need((OLD / name).read_bytes() == (ROOT / name).read_bytes(), 'original source unchanged: ' + name)
    for path in sorted(ROOT.glob('*.py')):
        ast.parse(path.read_text(), filename=path.name)
        need(True, 'Python AST only: ' + path.name)
    names = ['generate_reference.py', filename, 'hia_binary64_gaussian_pairwise.py', 'hia_binary64_profile_dispatch.py', 'pack_model.py', 'static_step_bound.py']
    patch = ''.join(''.join(difflib.unified_diff((OLD / name).read_text().splitlines(keepends=True), (ROOT / name).read_text().splitlines(keepends=True), fromfile='a/' + name, tofile='b/' + name)) for name in names)
    (ROOT / 'R1_TO_R2_SOURCE.patch').write_text(patch)
    result = {
        'schema': 'hepta.gaussian-pairwise.empty-output-spelling.static-check.r2',
        'status': 'passed_source_only',
        'parser_repository': 'TrillionniumFoundation/Hepta',
        'parser_commit': '4959d90065628ef211531e7272e74d4f980d11b3',
        'parser_path': 'hepta/hia_agent_assembly.py',
        'parser_blob': 'e197a77670b72a37b5e2ec34b8f8b7f76f8c06fa',
        'copied_lexical_rule': INSTRUCTION.pattern,
        'before': {'bytes': len(before), 'sha256': sha(before)},
        'after': {'bytes': len(after), 'sha256': sha(after)},
        'original_first_failure_line': failures[0],
        'changed_empty_output_lines': changed,
        'empty_output_opcodes': dict(sorted(kinds.items())),
        'graph': {key: bound[key] for key in ['functions', 'blocks', 'instructions_and_terminators']},
        'seed_static_tick_upper_bound': bound['bounds']['seed'],
        'step_static_tick_upper_bound': bound['bounds']['step'],
        'byte_identical_functions': sorted(name for name in old_functions if old_functions[name] == new_functions[name]),
        'checks_passed': len(CHECKS), 'checks': CHECKS,
        'actual': {'source_rendering': 1, 'source_count_arithmetic': 1, 'this_source_comparison': 1, 'candidate_import': 0, 'official_parse': 0, 'official_verification': 0, 'compiler': 0, 'vm': 0, 'native': 0, 'service': 0, 'owner': 0},
        'limit': 'Copied lexical spelling and text comparison do not replace the official parser, borrow/type verifier, emitter or numerical execution.'
    }
    (ROOT / 'R2_SOURCE_COMPARISON.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: result[key] for key in ['status', 'before', 'after', 'empty_output_opcodes', 'graph', 'checks_passed', 'actual']}, sort_keys=True))


if __name__ == '__main__':
    main()
