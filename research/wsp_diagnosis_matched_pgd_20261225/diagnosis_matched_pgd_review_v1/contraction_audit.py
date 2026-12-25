"""Exact scalar bounds on the ideal map; no optimizer or model call."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import sys
import time
import numpy as np

BASE=Path(__file__).resolve().parent
PROGRAM=BASE.parent/'diagnosis_matched_pgd_v1'
SCIENCE=BASE.parent/'diagnosis_matched_cloud_v2/collected/extracted/science'
sys.path.insert(0,str(PROGRAM))
import matched_core as core
import pgd_baseline as pgd

def rational(x):return Fraction(int(x['numerator']),int(x['denominator']))

def main():
    start=time.process_time();wall=time.perf_counter();rows=[]
    protocol=json.loads((PROGRAM/'PROTOCOL.json').read_text())
    for case in protocol['cases']:
        path=SCIENCE/case['case']/'EXACT_STATISTICS.json';saved=json.loads(path.read_text())
        stats={'G_exact':[[rational(v) for v in line] for line in saved['G_exact']],
               'N_exact':[[rational(v) for v in line] for line in saved['N_exact']],
               'g2':rational(saved['g2']),'n2_rows':[rational(v) for v in saved['n2_rows']]}
        stats['G']=np.asarray(stats['G_exact'],dtype=np.float64);stats['N']=np.asarray(stats['N_exact'],dtype=np.float64)
        R=core.fq(case['radius']['radius'])
        for domain,indices in [('full',tuple(range(10))),('row',(case['diagnosed_row'],))]:
            assert R>0 and stats['g2']>0
            n2=sum(stats['n2_rows'][i] for i in indices);assert n2>=4*R*R*stats['g2']
            settings=pgd.setup(stats,indices,float(R));eta=core.fq(settings['lr']);upper=core.fq(settings['L_upper'])
            assert eta*upper<=1 and upper*upper>=stats['g2']
            lower=core.fq(core.sqrt_out(stats['g2'],False));q=2/(2+eta*lower)
            assert 0<q<1
            power=q**1024;passed=power<=Fraction(1,1<<512);assert passed
            rows.append({'case':case['case'],'domain':domain,'stats_SHA256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'R':float(R),'eta':float(eta),'g_lower':float(lower),'contraction_upper_exact':core.rr(q),
                'contraction_upper_float':float(q),'exact_active_radius_verified':True,
                'exact_power_le_2_to_minus_512':passed,'ideal_distance_after_1024_le_R_times_2_to_minus_511':True})
    out={'scope':'ideal real arithmetic fixed-feature PGD only; not executed floating-point convergence','rows':rows,
         'optimizer_updates':0,'direct_solves':0,'model_calls':0,'test_labels_opened':0,
         'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall}
    with (BASE/'CONTRACTION_AUDIT.json').open('x') as stream:json.dump(out,stream,indent=2);stream.write('\n')
    print(json.dumps({'cases':len(rows),'all_exact_bounds_passed':True,'CPU_seconds':out['CPU_seconds'],'model_calls':0,'updates':0}))

if __name__=='__main__':main()
