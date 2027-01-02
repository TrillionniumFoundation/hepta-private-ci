#!/usr/bin/env python3
"""Bind reviewed actual032/recovery references; no phone command is launched."""
from pathlib import Path
import argparse,json,re
from operator_common import need,pin,checked,put,encoded
from qualification_contract import ROOT,MAIN,host_contract,decode
BASE=ROOT/'instrumentation-dualroot029-source-r1/PREFLIGHT029-DUALROOT.private.json'
BASE_SHA='a6dbe9d66a7d091bb39a95f8f1fe8695de123762d16f799af59d8e329d874ea7'
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--authority',type=Path,required=True);p.add_argument('--authority-sha256',required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--for-install',action='store_true');p.add_argument('--numeric-budget-seconds',type=int,default=300);a=p.parse_args()
 ref=pin(a.authority);need(ref['sha256']==a.authority_sha256,'reviewed exact actual032 authority')
 authority=decode(checked(ref));required={'schema','main_apk_sha256','main_install_result','latest_release','controller','guard','transport','emergency_consumer'}
 need(required<=set(authority)<=required|{'test_v3_install_result','predecessor'}and authority['schema']=='hepta.same-owner-qualification-authority032-wireless.v1'and authority['main_apk_sha256']==MAIN,'exact actual032 authority keys')
 need(a.out.is_absolute()and a.out.parent==ROOT and re.fullmatch(r'[A-Za-z0-9._-]+\.json',a.out.name),'fresh original-root private operator input')
 need(type(a.numeric_budget_seconds)is int and 30<=a.numeric_budget_seconds<=600,'unchanged original deadline budget range')
 need(pin(BASE)['sha256']==BASE_SHA,'historical dual-root input pin');cfg=decode(BASE.read_bytes())
 for k in('installed029','released_f1'):cfg.pop(k)
 cfg.update({k:v for k,v in authority.items()if k!='schema'})
 cfg.update(schema='hepta.same-owner-qualification-operator032-wireless.v1',actual032_authority=ref,numeric_budget_seconds=a.numeric_budget_seconds,
  native_build={'path':str(ROOT/'instrumentation-owner-build-r6/RESULT.json'),'bytes':88929,'sha256':'eb0fe3b3c49e3046d3a72be0303a1d7a85b35574547f68226d2047338ffd19e1'},
  signed_test_result={'path':str(ROOT/'instrumentation-sign-r3/RESULT.json'),'bytes':10806,'sha256':'89ba8387c2601f7d22d1b30369c342b07b70937edd69bf76031a42a44ba0cc08'},
  dualroot_success_result={'path':str(ROOT/'java-preflight029-dualroot-old11-once-r1/RESULT.json'),'bytes':122541,'sha256':'5ed796401438fd1923ba353aaddc8ada6e26d2aa7a2174b19cfd1f10deb7a0bb'},
  dualroot_success_observation={'path':str(ROOT/'java-preflight029-dualroot-old11-once-r1/JAVA-OBSERVATION.json'),'bytes':4308,'sha256':'970e8621c8566bf3038260b25deda6ca70c4a1e9b38224b58da6f3d78b10e290'})
 host_contract(cfg,require_installed=not a.for_install);put(a.out,encoded(cfg))
 print(json.dumps({'passed':True,'phone_operations':0,'for_install':a.for_install,'input':pin(a.out)}));return 0
if __name__=='__main__':raise SystemExit(main())
