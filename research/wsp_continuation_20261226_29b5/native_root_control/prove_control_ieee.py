"""Independent unsigned-Core to IEEE binary64 reference bridge."""
import argparse,hashlib,json,platform,time
from pathlib import Path
import z3
CORE_SHA='2dcf15a9b4266bfac47bc577a0b3c7b45a883526210cc7175b07634401ec33a8'
PARAMS=['phase','parent','root','price','q4','q5']
def pin(p):
    b=Path(p).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
from cfg_core_interpreter import interpret

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--core',type=Path,required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=False);start=time.monotonic();cpu=time.process_time()
    assert pin(a.core)['sha256']==CORE_SHA
    words=z3.BitVecs(' '.join(PARAMS),64);phase,parent,root,price,q4,q5=words
    actual,env=interpret(json.loads(a.core.read_bytes()),words)
    b=lambda n:z3.BitVecVal(n,64)
    p,x,y=[z3.fpBVToFP(w,z3.Float64()) for w in (price,q4,q5)]
    finite=lambda v:z3.And(z3.Not(z3.fpIsNaN(v)),z3.Not(z3.fpIsInf(v)))
    low=z3.FPVal('0.03',z3.Float64());high=z3.FPVal('0.12',z3.Float64())
    scope=z3.Or(z3.fpLT(p,low),z3.fpGT(p,high));scores=z3.And(finite(x),finite(y))
    valid=z3.And(z3.ULE(phase,b(1)),z3.ULE(parent,b(5)),z3.ULE(root,b(1)))
    terminal=z3.And(root==b(1),z3.UGE(parent,b(4)),z3.ULE(parent,b(5)))
    eligible=z3.And(valid,terminal,finite(p),scope)
    side=z3.If(z3.fpGT(y,x),b(5),z3.If(z3.fpGT(x,y),b(4),parent))
    reference=z3.If(z3.UGT(phase,b(1)),b(11),z3.If(z3.UGT(parent,b(5)),b(7),z3.If(z3.UGT(root,b(1)),b(8),z3.If(z3.Or(root==b(0),z3.ULT(parent,b(4))),parent,z3.If(z3.Not(finite(p)),b(6),z3.If(z3.Not(scope),parent,z3.If(phase==b(0),b(10),z3.If(z3.Not(scores),b(9),side))))))))
    queries=[
      ('all_384_bits_reference',actual!=reference,'unsat'),
      ('price_finiteness',env['price_valid']!=finite(p),'unsat'),
      ('finite_price_scope',z3.And(finite(p),env['scope']!=scope),'unsat'),
      ('score_finiteness',env['scores_valid']!=scores,'unsat'),
      ('finite_q4_order',z3.And(scores,env['choose_four']!=z3.fpGT(x,y)),'unsat'),
      ('finite_q5_order',z3.And(scores,env['choose_five']!=z3.fpGT(y,x)),'unsat'),
      ('request_ignores_scores',z3.And(eligible,phase==b(0),actual!=b(10)),'unsat'),
      ('bypass_ignores_price_and_scores',z3.And(valid,z3.Or(root==b(0),z3.ULT(parent,b(4))),actual!=parent),'unsat'),
      ('inside_scope_ignores_scores',z3.And(valid,terminal,finite(p),z3.Not(scope),actual!=parent),'unsat'),
      ('signed_zero_tie',z3.And(eligible,phase==b(1),z3.fpIsZero(x),z3.fpIsZero(y),actual!=parent),'unsat'),
      ('invalid_phase_priority',z3.And(z3.UGT(phase,b(1)),actual!=b(11)),'unsat'),
      ('invalid_parent_priority',z3.And(z3.ULE(phase,b(1)),z3.UGT(parent,b(5)),actual!=b(7)),'unsat'),
      ('invalid_root_priority',z3.And(z3.ULE(phase,b(1)),z3.ULE(parent,b(5)),z3.UGT(root,b(1)),actual!=b(8)),'unsat'),
      ('request_nonempty',z3.And(eligible,phase==b(0),actual==b(10)),'sat'),
      ('switch_to_four_nonempty',z3.And(eligible,phase==b(1),parent==b(5),scores,actual==b(4)),'sat'),
      ('switch_to_five_nonempty',z3.And(eligible,phase==b(1),parent==b(4),scores,actual==b(5)),'sat'),
      ('finite_tie_nonempty',z3.And(eligible,phase==b(1),scores,z3.fpEQ(x,y),actual==parent),'sat'),
      ('bad_scores_nonempty',z3.And(eligible,phase==b(1),z3.Not(scores),actual==b(9)),'sat'),
      ('bad_price_nonempty',z3.And(valid,terminal,z3.Not(finite(p)),actual==b(6)),'sat'),
      ('bypass_invalid_values_nonempty',z3.And(valid,root==b(0),z3.Not(finite(p)),z3.Not(scores),actual==parent),'sat')]
    checks=[]
    for name,formula,want in queries:
        solver=z3.Solver();solver.set(timeout=10000);solver.add(formula)
        path=a.out/(name+'.smt2');path.write_text(solver.to_smt2())
        ct=time.process_time();wt=time.monotonic();status=str(solver.check())
        row={'name':name,'expected':want,'status':status,'query':pin(path),'CPU_seconds':time.process_time()-ct,'wall_seconds':time.monotonic()-wt}
        if status=='sat':
            model=solver.model();row['witness_words_hex']={n:f'{model.eval(w,model_completion=True).as_long():016x}' for n,w in zip(PARAMS,words)}
        if status=='unknown':row['reason_unknown']=solver.reason_unknown()
        checks.append(row);(a.out/'CHECKS.public.json').write_text(json.dumps(checks,indent=2,sort_keys=True)+'\n')
        assert status==want,(name,status,want)
    libs=sorted({line.split()[-1] for line in Path('/proc/self/maps').read_text().splitlines() if 'libz3' in line and '/' in line});assert len(libs)==1
    result={'schema':'hepta.wsp.root-terminal-ieee-proof.v1','proved':True,'domain':'All 2^384 six-tuples of u64 words in identified unsigned-Core and IEEE Float64 SMT semantics','core':pin(a.core),'source':pin(__file__),'checks':checks,'checker':{'core_interpreter':pin(Path(__file__).with_name('cfg_core_interpreter.py')),'solver':'Z3','version':z3.get_version_string(),'python':platform.python_version(),'binding':pin(z3.__file__),'library':pin(libs[0])},'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,'new_native_calls':0,'new_model_calls':0,'new_worlds':0,'assumptions':['The identified small Core interpreter matches the admitted operations.','Python and Z3 semantics execute faithfully.','A separate supplied-ELF result is needed to connect Core to the actual image.'],'unproved':['Root flag and model generation provenance are caller obligations.','No model quality, population claim or adoption authority.','No kernel proof of the checker, Z3 or complete hardware ISA.']}
    assert pin(a.core)['sha256']==CORE_SHA
    (a.out/'RESULT.public.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'proved':True,'queries':len(checks),'CPU_seconds':result['CPU_seconds']}))
if __name__=='__main__':main()
