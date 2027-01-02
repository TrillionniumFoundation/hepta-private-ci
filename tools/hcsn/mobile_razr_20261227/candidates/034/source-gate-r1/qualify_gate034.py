"""Actual artifact positive and malformed request refusals; no phone calls."""
from pathlib import Path
import copy,hashlib,json,time,types
ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
SOURCE=ROOT/'source-gate-r1/controller_factory_functional_gate034.py'
SHA='89e7bb9be0540c42108ca95d568f393a6157d92e99e14a0b3a5961a37235a1c6'
def main():
 raw=SOURCE.read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
 api=types.ModuleType('actual034_gate');api.__file__=str(SOURCE);exec(compile(raw,str(SOURCE),'exec'),api.__dict__)
 out=ROOT/'gate-qualification-r1';out.mkdir(exist_ok=False)
 start=time.monotonic();result=api.verify_actual034(copy.deepcopy(api.EXPECTED))
 assert result['passed']is True and result['phone_operations']==0
 (out/'ACTUAL-PROOF.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 cases=[]
 x=copy.deepcopy(api.EXPECTED);x['signed_apk']['sha256']='0'*64;cases.append(('wrong_apk',x))
 x=copy.deepcopy(api.EXPECTED);x['build_result']['bytes']+=1;cases.append(('wrong_build_size',x))
 x=copy.deepcopy(api.EXPECTED);x['signing_input']['path']+='.other';cases.append(('wrong_signing_input',x))
 x=copy.deepcopy(api.EXPECTED);x.pop('sign_result');cases.append(('missing_signature_result',x))
 x=copy.deepcopy(api.EXPECTED);x['extra']=x['signed_apk'];cases.append(('unexpected_scope',x))
 rejects=[]
 for label,request in cases:
  try:api.verify_actual034(request)
  except RuntimeError:rejects.append(label)
  else:raise AssertionError('invalid request accepted: '+label)
 assert SOURCE.read_bytes()==raw
 report={'schema':'hepta.034.actual-successor-gate-qualification.v1','passed':True,
   'source':{'path':str(SOURCE),'bytes':len(raw),'sha256':SHA},'actual_positive':1,
   'expected_refusals':rejects,'phone_operations':0,'elapsed_seconds':time.monotonic()-start}
 (out/'RESULT.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
