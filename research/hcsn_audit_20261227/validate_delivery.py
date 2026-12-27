"""Check retained qualification/source identities and local delivery links."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess


AUDIT = Path(__file__).resolve().parent
REPO = AUDIT.parents[1]
HCSN = REPO / 'tools/hcsn'
PACKAGES = (
    ('sequential_preserved_edit_20261227', 'QUALIFICATION.json'),
    ('moving_contraction_20261227', 'results/final_verified/QUALIFICATION.json'),
    ('supervised_target_edit_20261227', 'QUALIFICATION_current.json'),
    ('temporal_target_edit_20261227', 'QUALIFICATION_recovered.json'),
    ('scaled_cascade_20261227', 'results/local/QUALIFICATION.json'),
    ('forward_tangent_edit_20261227', 'results/final_verified/QUALIFICATION.json'),
    ('forward_reverse_cost_20261227', 'results/local/QUALIFICATION.json'),
    ('feasible_target_control_20261227', 'results/prespecified/QUALIFICATION.json'),
    ('pareto_shared_control_20261227', 'results/prespecified/QUALIFICATION.json'),
    ('curvature_pareto_control_20261227', 'results/prespecified/QUALIFICATION.json'),
)


def validate():
    errors, records, compiled, links, derived = [], [], [], [], []
    tree = subprocess.check_output(
        ['git', 'ls-tree', '-r', '--name-only', 'HEAD'], cwd=REPO, text=True)
    tracked = set(tree.splitlines())
    documents = list(AUDIT.glob('*.md'))
    documents.extend((AUDIT / 'runtime').rglob('*.md'))
    documents.append(HCSN / 'hia_q30_boundary_20261222/README.md')
    sources = [*sorted(AUDIT.glob('*.py')), *sorted((AUDIT / 'figures').glob('*.py'))]
    sources.extend((AUDIT / 'runtime').glob('review_*_saved.py'))
    for folder, receipt in PACKAGES:
        path = HCSN / folder / receipt
        data = json.loads(path.read_text())
        identities = data.get('source_hashes', data.get('source_identities', {}))
        if not identities or data.get('passed') is not True:
            errors.append(str(path.relative_to(REPO)) + ': missing identity or pass status')
        mismatches = []
        for name, expected in identities.items():
            source = HCSN / name
            actual = hashlib.sha256(source.read_bytes()).hexdigest() if source.is_file() else None
            if actual != expected:
                mismatches.append(dict(path=name, expected=expected, actual=actual))
        errors.extend(mismatches)
        records.append(dict(path=str(path.relative_to(REPO)),
                            source_count=len(identities), mismatches=mismatches,
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        documents.extend((HCSN / folder).glob('*.md'))
        sources.extend((HCSN / folder).glob('*.py'))
    auxiliary = [AUDIT / 'FIXED_TARGET_DIAGNOSTICS.json', AUDIT / 'TARGET_LOWER_BOUND.json',
                 AUDIT / 'runtime/q30_remaining/COMPARATOR_CHECKS.json',
                 *sorted((AUDIT / 'figures').glob('*_sources.json'))]
    for path in auxiliary:
        data = json.loads(path.read_text())
        identities = dict(data.get('source_sha256', {}))
        base = REPO
        if path.name == 'COMPARATOR_CHECKS.json':
            identities, base = data['sources'], path.parent
            if data['passed'] is not True or not all(data['checks'].values()):
                errors.append(str(path.relative_to(REPO)) + ': comparator checks failed')
        def collect(value):
            if isinstance(value, dict):
                if isinstance(value.get('path'), str) and isinstance(value.get('sha256'), str):
                    name, expected = value['path'], value['sha256']
                    if name in identities and identities[name] != expected:
                        errors.append(str(path.relative_to(REPO)) + ': conflicting source identity')
                    identities[name] = expected
                for child in value.values():
                    collect(child)
            elif isinstance(value, list):
                for child in value:
                    collect(child)
        collect(data)
        mismatches = []
        if not identities:
            errors.append(str(path.relative_to(REPO)) + ': no auxiliary source identities')
        for name, expected in identities.items():
            source = (base / name).resolve()
            if not source.is_relative_to(REPO):
                mismatches.append(dict(path=name, error='outside project'))
                continue
            actual = hashlib.sha256(source.read_bytes()).hexdigest() if source.is_file() else None
            if actual != expected:
                mismatches.append(dict(path=name, expected=expected, actual=actual))
        errors.extend(mismatches)
        derived.append(dict(path=str(path.relative_to(REPO)), source_count=len(identities),
                            mismatches=mismatches, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for path in sorted(set(sources)):
        try:
            compile(path.read_bytes(), str(path), 'exec')
            compiled.append(str(path.relative_to(REPO)))
        except (OSError, SyntaxError) as error:
            errors.append(dict(path=str(path), error=str(error)))
    for path in sorted(set(documents)):
        text = re.sub(r'```.*?```', '', path.read_text(), flags=re.S)
        for target in re.findall(r'\]\(([^\s)]+)\)', text):
            if '://' in target or target.startswith(('#', 'mailto:', 'sandbox:')):
                continue
            target = target.split('#', 1)[0]
            resolved = (path.parent / target).resolve()
            try:
                relative = resolved.relative_to(REPO).as_posix()
            except ValueError:
                errors.append(dict(document=str(path), target=target, error='outside project'))
                continue
            present = resolved.exists() or relative in tracked
            links.append(dict(document=str(path.relative_to(REPO)), target=target, present=present))
            if not present:
                errors.append(dict(document=str(path.relative_to(REPO)), missing=target))
    return dict(schema='hepta.hcsn.delivery-integrity.v1',
                recorded_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                passed=not errors, source_records=records, auxiliary_records=derived, syntax_compiled=compiled,
                local_links=links, errors=errors,
                scope='Retained source and derived-input identities, Python syntax and documentation links; no scientific rerun or whole-repository CI claim')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = validate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(passed=result['passed'], records=len(result['source_records']),
                          auxiliary_records=len(result['auxiliary_records']),
                          compiled=len(result['syntax_compiled']), links=len(result['local_links']),
                          errors=result['errors']), ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
