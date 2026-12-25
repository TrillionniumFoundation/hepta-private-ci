"""Freeze read-only audit after pure arithmetic qualification, before data scan."""
import ast
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c
import core


def main():
    start = time.process_time()
    qualification = core.qualification()
    qualification.update(CPU_seconds=time.process_time()-start,core=c.pin(c.read(HERE/'core.py')))
    c.save(HERE,'QUALIFICATION.json',qualification)
    sources = {}
    for name in ('core.py','audit.py','freeze.py','CONTRACT.zh.md'):
        raw = c.read(HERE/name)
        if name.endswith('.py'):
            ast.parse(raw)
        sources[name] = c.pin(raw)
    risk = HERE.parent/'risk159_v1'
    protocol = dict(schema='hepta-risk159-affine-policy-audit-contract-v1',sources=sources,
        qualification=c.pin(c.read(HERE/'QUALIFICATION.json')),
        risk_protocol=c.pin(c.read(risk/'PROTOCOL.json')),
        preparation=c.pin(c.read(risk/'PREPARATION_RESULT.json')),
        evaluation=c.pin(c.read(risk/'EVALUATION_RESULT.json')),
        verification=c.pin(c.read(risk/'INDEPENDENT_VERIFICATION.json')),
        output='/tmp/wsp-risk159-policy-audit-7b12-v1',small_gap_threshold='1/1048576',
        scopes=['all_legal_states','teacher_reachable_union_both_laws'],
        numeric_scope='exact real affine functions of stored F64 words; not rounded matrix-product semantics',
        new_teacher_DPs=0,new_worlds=0,new_Actor=0,new_residual_head_forwards=0,
        new_gradients=0,new_fitted_parameters=0,prior_seven_label_results_unchanged=True,
        prior_256_confirmation_not_consumed=True,
        source_of_supports='existing two-law graphs; single saved learned teacher action policy',
        limits=dict(CPU_soft=240,CPU_hard=260,wall=300,AS=2*1024**3,file=4*1024**2,total_output=64*1024**2),
        status_at_freeze='no actual 177-world audit data scanned')
    c.save(HERE,'PROTOCOL.json',protocol)
    print(c.encoded(dict(protocol=c.pin(c.read(HERE/'PROTOCOL.json')),qualification=qualification)).decode())


if __name__ == '__main__':
    main()
