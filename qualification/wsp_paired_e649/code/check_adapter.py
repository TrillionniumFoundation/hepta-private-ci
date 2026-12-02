"""Meaningful admission checks for the backend-specific semantic differences."""
import hashlib
import json
from pathlib import Path
import sys
import mlx.core as mx
import numpy as np
from exact_mlx import filtered_logits, GeneratedPresence, RawOffsetRMSNorm, sample_seed
from grading import grade, extract

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"upstream/exp8_math/code"))
import st_numpy as S

def reference(z, k=20, p=.95, temperature=.6):
    z = z.astype(np.float64) / temperature
    ix = np.argsort(z, axis=-1, kind="stable")
    a = np.take_along_axis(z, ix, axis=-1)
    a[a < a[:, -k:-k+1]] = -np.inf
    prob = np.exp(a - np.max(a, axis=-1, keepdims=True))
    prob /= prob.sum(-1, keepdims=True)
    mask = np.cumsum(prob, axis=-1) <= 1-p
    mask[:, -1] = False
    a[mask] = -np.inf
    out = np.empty_like(a)
    np.put_along_axis(out, ix, a, axis=-1)
    return out

def main(numeric_only=False):
    rng = np.random.default_rng(649)
    fixtures = [rng.normal(size=(1, 256)).astype(np.float32) for _ in range(24)]
    fixtures += [np.zeros((1,256),np.float32),
                 np.tile(np.arange(32,dtype=np.float32),8).reshape(1,-1)]
    numeric = []
    for z in fixtures:
        actual = np.asarray(filtered_logits(mx.array(z)))
        expected = reference(z)
        if not np.array_equal(np.isfinite(actual),np.isfinite(expected)):
            raise ValueError("Sampler support differs from independent reference")
        finite = np.isfinite(expected)
        error = float(np.max(np.abs(actual[finite]-expected[finite])))
        if error > 1e-5:
            raise ValueError("Sampler values differ")
        numeric.append(error)
    proc = GeneratedPresence()
    first = np.asarray(proc(mx.array([7]),mx.zeros((1,32))))
    second = np.asarray(proc(mx.array([7,4]),mx.zeros((1,32))))
    third = np.asarray(proc(mx.array([7,4,4]),mx.zeros((1,32))))
    fourth = np.asarray(proc(mx.array([7,4,4,9]),mx.zeros((1,32))))
    assert np.all(first==0) and second[0,7]==0 and second[0,4]==-1.5
    assert np.array_equal(second,third) and fourth[0,9]==-1.5
    norm = RawOffsetRMSNorm(8,1e-6)
    weights = np.array([.001,.003,.007,-.003,.021,-.014,.0007,.05],np.float32)
    x = np.array([[.1,.2,-.3,.4,.7,-.8,1.5,-2.]],np.float32)
    norm.weight=mx.array(weights,dtype=mx.bfloat16)
    inp=mx.array(x,dtype=mx.bfloat16)
    output=np.asarray(norm(inp).astype(mx.float32))
    x0=np.asarray(inp.astype(mx.float32));w0=np.asarray(norm.weight.astype(mx.float32))
    expected=x0/np.sqrt(np.mean(x0*x0,-1,keepdims=True)+1e-6)*(1+w0)
    expected=S.bf16_to_f32(S.bf16_bits(expected))
    assert np.array_equal(output,expected)
    assert sample_seed("x",0)==sample_seed("x",0) and sample_seed("x",0)!=sample_seed("x",1)
    cases=[(r"\boxed{72}","72",True),(r"\boxed{\frac{1}{2}}","0.5",True),
           (r"<think>\boxed{2}</think>answer \boxed{3}","3",True),
           (r"\boxed{3} final \boxed{4","3",False),(r"\boxed{7}","8",False)]
    grades=[]
    for text,gold,correct in ([] if numeric_only else cases):
        result=grade(text,gold)
        assert result["correct"]==correct,(text,result)
        assert result["grader_error"] is None,result
        grades.append(result)
    report={"sampler_fixtures":len(fixtures),"sampler_max_finite_logit_error":max(numeric),
            "grade_admitted":not numeric_only,"presence_prompt_exclusion":True,"presence_duplicate_once":True,
            "original_offset_norm_fp32_equation":True,"grader_cases":grades,
            "source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in [Path(__file__),ROOT/"code/exact_mlx.py",ROOT/"code/grading.py"]}}
    (ROOT/("evidence/numeric_admission.json" if numeric_only else "evidence/adapter_checks.json")).write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report),flush=True)

if __name__=="__main__":
    main(numeric_only="--numeric-only" in sys.argv)

