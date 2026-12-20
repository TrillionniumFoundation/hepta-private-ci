"""Independent integer/Fraction audit of saved F32 policy words; no model imports."""
from pathlib import Path
from fractions import Fraction
import hashlib
import io
import json
import lzma
import zipfile

BASE = Path('/workspace/scratch/722d298732ac/.audit_tmp')
OUT = BASE / 'count_stability_control_peer_v1'
ROOT = BASE / 'f32_paired_law_floor_v1'
checks = []

def check(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})
    if not ok:
        raise ValueError(name)

def ident(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def rational(x):
    return Fraction(int(x[0]), int(x[1]))

def record(x):
    return [str(x.numerator), str(x.denominator)]

def exact_policy(node, label):
    check(label+'/all_legal', node['legal_actions'] == list(range(5)))
    raw = bytes.fromhex(node['policy_f32_hex'])
    check(label+'/20_bytes', len(raw) == 20)
    weights = []
    for j in range(5):
        word = int.from_bytes(raw[4*j:4*j+4], 'little')
        exponent = (word >> 23) & 255
        fraction = word & ((1 << 23)-1)
        check(label+f'/word{j}_positive_finite', word >> 31 == 0 and exponent < 255 and (exponent or fraction))
        weights.append(fraction if exponent == 0 else ((1 << 23)+fraction) << (exponent-1))
    denominator = sum(weights)
    p = [Fraction(w, denominator) for w in weights]
    for j in range(5):
        check(label+f'/probability{j}', p[j] == rational(node['normalized_represented_probabilities'][j]))
    quotients = [divmod(11*w, denominator) for w in weights]
    floors = [x[0] for x in quotients]
    remainders = [x[1] for x in quotients]
    remaining = 11-sum(floors)
    check(label+'/remaining_domain', 0 <= remaining < 5)
    order = sorted(range(5), key=lambda j: (-remainders[j], j))
    selected = set(order[:remaining])
    counts = [1+floors[j]+int(j in selected) for j in range(5)]
    check(label+'/saved_counts', counts == node['integer_counts'] and sum(counts) == 16)
    distance = Fraction(min(min(r, denominator-r) for r in remainders), denominator)
    differences = [remainders[i]-remainders[j] for i in selected for j in range(5) if j not in selected]
    gap = Fraction(min(differences), denominator) if differences else None
    radius = distance/11 if gap is None else min(distance/11, gap/22)
    answer = {'rho': record(radius), 'floor_distance': record(distance),
              'cut_gap': None if gap is None else record(gap), 'floors': floors,
              'selected': sorted(selected), 'counts': counts,
              'cut_tie_with_all_nonintegral_quota': distance > 0 and gap == 0}
    return p, answer

def main():
    new_path = BASE / 'f32_exact_failure_50559105032/Shared_Audio_Exact_F32_50559105032_Originals.zip'
    new_raw = new_path.read_bytes()
    check('new_zip_pinned', len(new_raw) == 7258602 and hashlib.sha256(new_raw).hexdigest() == '98943b9df93ac175a3919cbfdd1974b3443020467649f4b88ac31178b9796404')
    new_zip = zipfile.ZipFile(io.BytesIO(new_raw))
    check('new_zip_unique48', len(new_zip.namelist()) == len(set(new_zip.namelist())) == 48)
    input_raw = new_zip.read('INPUT.json')
    check('input_full_git', ident(input_raw)['git_blob'] == '2f702e5af394b9373b058430809c7cc4b2054358')
    spec = json.loads(input_raw)
    manifest_raw = new_zip.read('run_01/ARTIFACT_MANIFEST.json')
    check('new_manifest_full_git', ident(manifest_raw)['git_blob'] == '56a099bcd940a974a17de23c2459430a34866a59')
    manifest = {r['name']: r for r in json.loads(manifest_raw)['files']}
    old_compressed = (BASE / 'originals_59_failed_prefix.zip.xz').read_bytes()
    check('old_xz_pinned', len(old_compressed) == 3961184 and hashlib.sha256(old_compressed).hexdigest() == '27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130')
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    old_raw = decoder.decompress(old_compressed, max_length=(96 << 20)+1)
    check('old_zip_complete_pin', decoder.eof and not decoder.unused_data and len(old_raw) == 23360175 and hashlib.sha256(old_raw).hexdigest() == 'ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67')
    old_zip = zipfile.ZipFile(io.BytesIO(old_raw))
    report_raw = (ROOT / 'COUNT_MARGINS.json').read_bytes()
    report = json.loads(report_raw)
    check('root_saved_rows72', len(report['rows']) == 72)
    check('root_saved_checks675', report['check_count'] == len(report['checks']) == 675 and all(r['passed'] for r in report['checks']))
    rows = []
    for c in range(8):
        pin = spec['roles'][f'tree_{c:02d}']
        ob = old_zip.read(pin['member'])
        check(f'old_tree{c}_identity', len(ob) == pin['bytes'] and hashlib.sha256(ob).hexdigest() == pin['sha256'])
        name = f'train_baseline/tree_{c:02d}.json'
        nb = new_zip.read('run_01/'+name)
        pin = manifest[name]
        check(f'new_tree{c}_identity', len(nb) == pin['bytes'] and hashlib.sha256(nb).hexdigest() == pin['sha256'])
        old, new = json.loads(ob), json.loads(nb)
        check(f'context{c}_9paired', old['video_id'] == new['video_id'] and len(old['policy_nodes']) == len(new['policy_nodes']) == 9)
        for h in range(9):
            a, da = exact_policy(old['policy_nodes'][h], f'{c}/{h}/old')
            b, db = exact_policy(new['policy_nodes'][h], f'{c}/{h}/new')
            delta = max(abs(x-y) for x,y in zip(a,b))
            same = da['counts'] == db['counts']
            forward = delta < rational(da['rho'])
            reverse = delta < rational(db['rho'])
            row = {'context': c, 'video_id': old['video_id'], 'node': h, 'old': da, 'new': db,
                   'observed_probability_linf': record(delta), 'counts_equal': same,
                   'covered_by_old_sufficient_radius': forward, 'covered_by_new_sufficient_radius': reverse}
            saved = report['rows'][9*c+h]
            for side in ['old','new']:
                for key in row[side]:
                    check(f'{c}/{h}/{side}/root_report/{key}', row[side][key] == saved[side][key])
                check(f'{c}/{h}/{side}/decimal_annotation', float(rational(row[side]['rho'])) == saved[side]['rho_decimal'])
            for key in ['context','video_id','node','observed_probability_linf','counts_equal','covered_by_old_sufficient_radius','covered_by_new_sufficient_radius']:
                check(f'{c}/{h}/root_report/{key}', row[key] == saved[key])
            check(f'{c}/{h}/decimal_delta', float(delta) == saved['observed_probability_linf_decimal'])
            check(f'{c}/{h}/radius_implication', not (forward or reverse) or same)
            rows.append(row)
    changed = [r for r in rows if not r['counts_equal']]
    summary = {'old_cut_ties': sum(r['old']['cut_tie_with_all_nonintegral_quota'] for r in rows),
               'new_cut_ties': sum(r['new']['cut_tie_with_all_nonintegral_quota'] for r in rows),
               'observed_changes_inside_old_radius': sum(r['covered_by_old_sufficient_radius'] for r in rows)}
    for k,v in summary.items():
        check('root_summary/'+k, report[k] == v)
    check('changed_exact_keys', [(r['video_id'],r['node']) for r in changed] == [('P08_25',0),('P12_05',7),('P12_05',8)])
    check('changed_root_report', [(r['video_id'],r['node']) for r in report['counts_changed']] == [(r['video_id'],r['node']) for r in changed])
    for name in ['COUNT_STABILITY_ZH.md','read_count_margins.py','COUNT_MARGINS.json']:
        check('root_file_retained/'+name, (ROOT/name).is_file())
    result = {'schema': 'hepta.hamilton.control.saved-count-audit.v1', 'status': 'COMPLETE_SAVED_DATA_ONLY',
              'source_method': 'u32 words to common 2^-149 integer units; integer quotient/remainder Hamilton; exact Fraction comparisons',
              'inputs': {'old_xz': ident(old_compressed),'new_zip': ident(new_raw),'input': ident(input_raw),'manifest': ident(manifest_raw),
                         'root_proof': ident((ROOT/'COUNT_STABILITY_ZH.md').read_bytes()),'root_reader': ident((ROOT/'read_count_margins.py').read_bytes()),'root_report': ident(report_raw)},
              'summary': summary,'counts_changed': changed,'rows': rows,'check_count': len(checks),
              'all_passed': all(x['passed'] for x in checks),'candidate_imports': 0,'ROOT_reader_executed': False,
              'new_model_DP_LP_exp_log_calls': 0,'limitations': ['Sufficient local real-simplex radius, not necessary condition.',
               'Observed 144 records do not certify any full floating-point backend error bound.',
               'P50 membership does not certify unchanged law or quality floors.']}
    for name,value in [('REPORT.json',result),('CHECKS.json',checks)]:
        with (OUT/name).open('x') as f:
            json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({'checks':len(checks),'all_passed':result['all_passed'],**summary,
                      'changed':[(r['video_id'],r['node']) for r in changed]},ensure_ascii=False))

if __name__ == '__main__':
    main()
