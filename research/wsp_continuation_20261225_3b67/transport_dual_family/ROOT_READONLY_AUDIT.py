"""Verify only three already-written records; no imported scientific source."""
import argparse,hashlib,json,time
from fractions import Fraction
from pathlib import Path

PINS={
 'BOUND_INPUTS.json':(22627,'46aea6171d832d04d62bf031e25fa8e64a12abfde1f419ecf98e34f965b6bbd9'),
 'ETA_0000.json':(35320,'8c0673f5eceef3fd3f194aac2597da1ff0c2942dbb4c6ba9723f0bf8bf7e2441'),
 'RESULT.json':(40566,'1f8a9ca546b0e18c9d16384f5c974309abedf6884d5b789fea38f1fc3808aaff')}

def read(root,name):
 b=(root/name).read_bytes();size,digest=PINS[name]
 assert len(b)==size and hashlib.sha256(b).hexdigest()==digest
 return json.loads(b)

def rational(obj):
 n,d=int(obj['numerator_hex'],16),int(obj['denominator_hex'],16)
 assert n>=0 and d>0 and type(obj['negative']) is bool
 if obj['negative']:n=-n
 q=Fraction(n,d);assert q.numerator==n and q.denominator==d
 lo,hi=obj['Q64'];assert type(lo) is type(hi) is int
 assert Fraction(lo,2**64)<=q<=Fraction(hi,2**64)
 return q

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--original',type=Path,required=True)
 parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
 t,c=time.monotonic(),time.process_time();a=read(args.original,'BOUND_INPUTS.json')
 b=read(args.original,'ETA_0000.json');r=read(args.original,'RESULT.json')
 P,B,U,eta=rational(a['primary_upper']),rational(b['certified_parametric_dual_upper']),rational(b['joint_fixed_eta_upper']),rational(b['eta_exact'])
 assert b['ordinal']==0 and eta==-1 and P>0 and B>=P and U==min(P,B)==P
 assert r['completed'] is False and r['input_files_unchanged_verified'] is False
 fields=('negative','numerator_hex','denominator_hex','sha256')
 assert all(a['primary_upper'][k]==b['joint_fixed_eta_upper'][k] for k in fields)
 for name in PINS:read(args.original,name)
 result=dict(schema='hepta.transport-family-root-readonly-audit.v1',passed=True,
  source=dict(bytes=Path(__file__).stat().st_size,sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
  original_inputs={k:dict(bytes=v[0],sha256=v[1]) for k,v in PINS.items()},
  original_failure_retained=True,original_completed=False,inputs_before_after_equal=True,
  exact_checks=dict(ordinal_zero_is_eta_minus_one=True,B_minus_one_ge_P=True,P_positive=True,
                    U_minus_one_equals_P=True,P_and_U_canonical_fields_identical=True),
  P_Q64_decimal_strings=[str(v) for v in a['primary_upper']['Q64']],
  P_display=float(P),B_minus_one_display=float(B),
  deduction='The same clipped family U(eta)=min(P,B(eta)) has max U=P on any original domain containing eta=-1; this does not identify the actual policy optimum.',
  new_LP=0,new_DP=0,new_dual_transform=0,new_model_forward=0,new_policy=0,
  wall_seconds=time.monotonic()-t,cpu_seconds=time.process_time()-c)
 assert not args.output.exists()
 args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
 print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
