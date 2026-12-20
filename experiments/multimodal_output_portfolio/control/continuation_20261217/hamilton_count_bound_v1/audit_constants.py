"""Pure rational constants and saved counts; no model, DP, exp or log imports."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'same_ce_dual_dp_v1' / 'actual_local_one'
checks = []

def need(name, ok):
    checks.append({'name': name, 'passed': bool(ok)})
    if not ok:
        raise ValueError(name)

need('sharp_ratio', F(47, 64) / F(1, 32) == F(47, 2))
need('sharp_quota_sum', F(47, 5) + 4*F(2, 5) == 11)
need('sharp_all_remainders', F(47, 5)-9 == F(2, 5))
need('sharp_two_residual_seats', 11-9 == 2)
need('sharp_counts_sum', sum([11, 2, 1, 1, 1]) == 16)
need('count10_quota_sum', F(44, 5) + 4*F(11, 20) == 11)
need('count10_target_remainder_first', F(44, 5)-8 > F(11, 20))
need('count10_three_residual_seats', 11-8 == 3)
need('count10_counts_sum', sum([10, 2, 2, 1, 1]) == 16)
need('positive_only_12_quotas', F(32, 3) + 4*F(1, 12) == 11)
need('positive_only_12_remainder', F(32, 3)-10 > F(1, 12))
need('positive_only_12_counts_sum', sum([12, 1, 1, 1, 1]) == 16)
need('ratio21_quota_upper', F(11*21, 21+4) == F(231, 25))
need('ratio21_remainder_separation', F(231, 25)-9 == F(6, 25) < F(9, 21))
need('ratio21_rival_upper', 2-F(27, 21) == F(5, 7) < 1)
need('sharp_threshold_target_quota', F(11)*F(47, 2)/(F(47, 2)+4) == F(47, 5))
need('threshold_algebra', 11-9 == 2 and 9*4+11 == 47)
need('series_first_five', sum(F(1, n) for n in [1, 1, 2, 6, 24]) == F(65, 24))
need('series_tail_majorant', F(1, 120)/(1-F(1, 6)) == F(1, 100))
need('series_sum_bound', F(65, 24)+F(1, 100) == F(1631, 600) < F(11, 4))
need('cube_bound', F(11, 4)**3 == F(1331, 64) < 21 < F(47, 2))
need('relative_error_threshold', F(21)*(1+F(5, 89))/(1-F(5, 89)) == F(47, 2))
need('cap_vertex', sum([10, 3, 1, 1, 1]) == 16)
need('cap_conditional_mass', F(10, 16)*F(1, 2) == F(5, 16))
need('cap_cost_negative_example', F(-30-3+2+5, 16) == F(3+9*(-3)+2*(-1), 16) == F(-13, 8))
need('cap_cost_difference', F(-13, 8)-F(-15, 8) == F(2, 8))

raw = (BASE / 'FINAL_CERTIFICATES.json').read_bytes()
data = json.loads(raw)
need('actual_final_identity', hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == '99471c2eb558cfd25eef3725c7a4e2d4f409363e')
need('actual_final_json_object', isinstance(data, dict))
print(json.dumps({'count': len(checks), 'all_passed': all(x['passed'] for x in checks), 'keys': list(data)}, ensure_ascii=False))
(HERE / 'CHECKS.json').write_text(json.dumps({'schema': 'hamilton-count-bound-constants-v1', 'scope': 'rational constants and fixed saved file identity only; no Hamilton/model/DP evaluation', 'checks': checks}, ensure_ascii=False, indent=2)+'\n')
