"""Read and recount retained results, without model, DP, optimizer, or training."""
from pathlib import Path
from zipfile import ZipFile
from fractions import Fraction
import hashlib
import json

root = Path(__file__).resolve().parent
path = root / 'Hepta_Q147_Fixed_Point_Validation_20261220_R1_Private_Result.zip'
raw = path.read_bytes()
assert len(raw) == 7270540
assert hashlib.sha256(raw).hexdigest() == '2a8f821d18ba3a3955e61590e2195c5286a78257c7cda273dc0e9d27b1c2b820'
with ZipFile(path) as z:
    manifest_bytes = z.read('event/COMPLETED_EVIDENCE_MANIFEST.json')
    assert len(manifest_bytes) == 20546
    assert hashlib.sha256(manifest_bytes).hexdigest() == '336af6d67db193748be2fff841604a134f3886efc3cd90db5f13c693fb06e596'
    manifest = json.loads(manifest_bytes)
    assert len(z.namelist()) == 148 and len(manifest['files']) == 146
    preparation_member = 'preparation_original/Hepta_Q147_Fixed_Point_Validation_20261220_R1_Private_Preparation.zip'
    expected = {'event/' + p for p in manifest['files']} | {'event/COMPLETED_EVIDENCE_MANIFEST.json', preparation_member}
    assert expected == set(z.namelist()) and len(set(z.namelist())) == len(z.namelist())
    checked_bytes = 0
    for name, binding in manifest['files'].items():
        b = z.read('event/' + name)
        assert len(b) == binding['bytes'] and hashlib.sha256(b).hexdigest() == binding['sha256'], name
        checked_bytes += len(b)
    preparation = z.read(preparation_member)
    assert len(preparation) == 2683434
    assert hashlib.sha256(preparation).hexdigest() == '45c2cf12868ff1642220cff7f894c64f152a8999ac468d797b9224fbc0c86e18'
    result_bytes = z.read('event/public/RESULT.json')
    assert len(result_bytes) == 6836 and hashlib.sha256(result_bytes).hexdigest() == '3fe8efaef46f0dd7481bbb1350fe3cca1d2f52ea67bf3fdc441f7d788dc48bb7'
    result = json.loads(result_bytes)
    replay = json.loads(z.read('event/private/COMPLETE_REPLAY_RESULT.private.json'))
    exact = json.loads(z.read('event/private/EXACT_CHECK.private.json'))
    assert result['accepted'] is True and exact['primal_pass'] is True
    assert exact['constraint_count'] == 36364 and not exact['negative_constraint_indices']
    assert {k:v for k,v in replay.items() if k != 'world_summaries'} == result['validation']
    assert len(replay['world_summaries']) == 33
    summaries = sorted(n for n in z.namelist() if n.startswith('event/private/replay/') and n.endswith('_summary.private.json'))
    assert len(summaries) == 33
    accumulated = {base:{'improved_state_law_pairs':0,'unchanged_state_law_pairs':0,
                         'decreased_state_law_pairs':0,'improved_roots':0,
                         'unchanged_roots':0,'decreased_roots':0}
                   for base in ('parent','reference','v1')}
    changed_actions = 0
    for expected_summary, member in zip(replay['world_summaries'], summaries):
        world = json.loads(z.read(member))
        assert world == expected_summary
        changed_actions += world['changed_actions_vs_R3_and_reference']
        assert set(world['laws']) == {'independent','learned'}
        for law in world['laws'].values():
            for base, totals in accumulated.items():
                row = law['vs_' + base]
                for stem in ('improved','unchanged','decreased'):
                    totals[stem + '_state_law_pairs'] += row[stem + '_states']
                delta = Fraction(row['root_delta_exact'])
                stem = 'improved' if delta > 0 else 'decreased' if delta < 0 else 'unchanged'
                totals[stem + '_roots'] += 1
    assert accumulated == result['validation']['comparisons']
    assert changed_actions == result['validation']['changed_actions_vs_R3_and_reference'] == 7
    (root / 'ORIGINAL_RESULT.json').write_bytes(result_bytes)
receipt = {'schema':'hepta.wsp.external-fixedpoint-retained-byte-review.v1',
           'archive_library_file_id':'libfile_fde3_f-96d66f26bc38819186c186dad6d6b058_8da960a3c0b48191a74898256d846263',
           'archive_bytes':len(raw),'archive_sha256':hashlib.sha256(raw).hexdigest(),
           'manifest_files_fully_verified':146,'manifest_content_bytes':checked_bytes,
           'separate_preparation_original_bytes_verified':True,
           'archive_members_CRC_and_SHA_verified':148,'world_summaries_recounted':33,
           'original_RESULT_bytes':len(result_bytes),'original_RESULT_sha256':hashlib.sha256(result_bytes).hexdigest(),
           'exact_original_verdict_read':True,'recount':accumulated,'changed_actions':changed_actions,
           'model_Actor_DP_LP_training_executions':0,
           'scope':'Complete saved-byte verification and summary recount. No independent model/DP or exact-constraint recomputation.',
           'earlier_manifest_introspection_failures':[{'chunk':'7a17b0','kind':'dict mistakenly sliced; read-only; no archive changes'},
               {'chunk':'78c767','kind':'assumed147 manifest-bound files; actual146 plus independently bound original preparation ZIP and manifest'}]}
(root / 'ROOT_RETAINED_BYTES_REVIEW.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
