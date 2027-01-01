from pathlib import Path
import ast, difflib, hashlib, json
old = Path('/workspace/scratch/282018167c22/r394_nonuniform_fee_source_v1')
root = Path('/home/agent/ndu-r395-joint-moment-state')
before = (old/'RUN_OWNER.py').read_text()
after = before
changes = {
    'Create-only bounded owner for one new nonuniform fee and multi-event qualification.':
        'Create-only bounded owner for one new joint-moment eight-law qualification.',
    'MODULES = ("variance_history_types", "signed_fee_transport", "qualify_nonuniform_fees12")':
        'MODULES = ("joint_moment_state", "qualify_joint_moments")',
    'ndu-nonuniform-fees-fixed12-282018-r393-local-v1':
        'ndu-joint-moments-fixed8-282018-r395-local-v1',
    'NONUNIFORM_FEES_FIXED12_CONDITIONAL_MATH_ONLY':
        'JOINT_MOMENTS_FIXED8_CONDITIONAL_MATH_ONLY',
    'module_objects["qualify_nonuniform_fees12"]':
        'module_objects["qualify_joint_moments"]',
    'hepta.nonuniform-fees.fixed12.local-actual.v1':
        'hepta.joint-moments.fixed8.local-actual.v1',
    'imports_entered == imports_returned == 3':
        'imports_entered == imports_returned == 2',
    'NONUNIFORM_FEES_AND_THREE_FOUR_EVENT_CONDITIONAL_REFERENCES_ONLY':
        'JOINT_MOMENTS_DIRECT_REFERENCE_AND_CONDITIONAL_CALIBRATION_ONLY',
    '"reference_vertices_returned": report.get("reference_vertices_returned")':
        '"direct_references": report.get("direct_references")',
    '"exact_risk_returned": report.get("exact_risk_returned")':
        '"exact_risk_references": report.get("exact_risk_references")',
}
for a,b in changes.items():
    assert after.count(a) == 1, a
    after = after.replace(a,b)
start = after.index('        if (len(report["rows"]), report["calls_entered"]')
end = after.index('        if report["first_error"]', start)
after = after[:start] + '''        if (len(report["rows"]), report["calls_entered"], report["calls_returned"],
                report["expected_refusals"], report["direct_references"],
                report["exact_risk_references"], len(report["error_bounds"]),
                len(report["profiles"])) != (8, 53, 38, 15, 27, 7, 3, 3):
            raise ValueError("fixed qualification counts changed")
''' + after[end:]
assert 'nonuniform' not in after and 'reference_vertices' not in after
ast.parse(after)
with (root/'RUN_OWNER.py').open('x') as out: out.write(after)
with (root/'OWNER_ONLY_DIFF.patch').open('x') as out:
    out.write(''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                         fromfile='fixed12/RUN_OWNER.py',tofile='fixed8/RUN_OWNER.py')))
raw=(old/'RUN_ONCE.py').read_bytes()
with (root/'RUN_ONCE.py').open('xb') as out: out.write(raw)
assert hashlib.sha256(raw).hexdigest() == '2ac12c51f5945517c0d90d2caee56679738daf588392df8e6362b22a4c123777'
print(json.dumps({'owner_bytes':len(after.encode()),'owner_sha256':hashlib.sha256(after.encode()).hexdigest(),
                  'owner_lines':len(after.splitlines()),'launcher_unchanged':True,'candidate_executed':False}))

