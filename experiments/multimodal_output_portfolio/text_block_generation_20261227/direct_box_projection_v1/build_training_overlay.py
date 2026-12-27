"""Text-only construction of a separately named source revision; no imports."""
from pathlib import Path
import ast
import difflib
import hashlib
import json

BASE = Path('/workspace/scratch/29c21622cfa1/ndu_text_block_owner_v2_runner/source/research/tb2_training.py')
HERE = Path(__file__).resolve().parent
BASE_SHA = 'b9f5550beef63c37f57f0692d3f7e68185d69005fa825a23c46a61f80adf83f8'


def main():
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA:
        raise ValueError('Exact original training source required')
    old = raw.decode(); new = old
    replacements = [
        ('from tb2_contract import BETA,LP_METHOD,LP_OPTIONS\n',
         'from tb2_contract import BETA,LP_METHOD,LP_OPTIONS\nfrom tb2_box_projection import project_parameters\n'),
        ("        or not np.isfinite(x).all() or np.any(np.abs(x[:6392])>4)\n",
         "        or not np.isfinite(x).all()\n"),
        ("    values=[];v=x[:6392].reshape(4,94,17)\n",
         "    projected,projection=project_parameters(x)\n"
         "    report.update(projected_x=projected,parameter_projection=projection)\n"
         "    values=[];v=projected[:6392].reshape(4,94,17)\n"),
        ("reason='positive exact margins of returned F64 words' if minimum>0 else 'nonpositive exact returned-word margin'",
         "reason='positive exact margins of projected F64 words' if minimum>0 else 'nonpositive exact projected-word margin'"),
        ("        vectors=returned['x'][:6392].reshape(4,94,17)\n",
         "        vectors=check['projected_x'][:6392].reshape(4,94,17)\n"),
    ]
    for before, after in replacements:
        if new.count(before) != 1:
            raise ValueError('Unique exact source delta required: ' + repr(before))
        new = new.replace(before, after, 1)
    ast.parse(new); compile(new, 'proposed/tb2_training.py', 'exec')
    projector = (HERE / 'tb2_box_projection.py').read_bytes()
    ast.parse(projector); compile(projector, 'tb2_box_projection.py', 'exec')
    out = HERE / 'proposed'
    out.mkdir(exist_ok=False)
    (out / 'tb2_training.py').write_text(new)
    (out / 'tb2_box_projection.py').write_bytes(projector)
    patch = ''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                        fromfile='original/tb2_training.py', tofile='proposed/tb2_training.py'))
    (HERE / 'TRAINING_PROJECTION.patch').write_text(patch)
    report = {'schema': 'ndu.T.box-projection.source-overlay.v1',
              'base': {'path': str(BASE), 'bytes': len(raw), 'sha256': BASE_SHA},
              'files': {p.name: {'bytes': len(p.read_bytes()),
                        'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir()},
              'delta': 'five exact replacements plus one new pure postprocessor module',
              'original_source_changed': False, 'scientific_modules_imported': 0,
              'LP_or_generation_or_scoring_runs': 0,
              'existing_named_Meter_call_count_unchanged': True,
              'new_internal_postprocessor_call_per_successful_finite_LP': 1,
              'retained_return_array_and_record_byte_changes_require_new_profile_accounting': True,
              'separate_from_memory_only_revision': True}
    (HERE / 'SOURCE_OVERLAY.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
