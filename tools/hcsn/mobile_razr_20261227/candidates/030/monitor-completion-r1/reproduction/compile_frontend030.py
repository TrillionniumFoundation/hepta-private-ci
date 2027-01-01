#!/usr/bin/env python3
"""Reconstruct the missing saved frontend entry from its real recorded argv.

This is a new reproducibility helper, not the original inline build script.
It only creates compile-r1 in an isolated replay root. No APK or phone actions.
"""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path

ORIGINAL=Path('/home/qq/hepta-razr-d1b5e200-controller029-r1/flight-monitor-deadline-r1')
TC=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
RECORDED_SHA='f8d3f5a3ef741cc8656c149511d9b303a1f57864e765cb9a10b99af3366b1b76'

def need(ok,why):
    if not ok:raise RuntimeError(why)

def pin(path):
    p=Path(path);b=p.read_bytes()
    return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--root',type=Path,required=True)
    a.add_argument('--recorded-receipt',type=Path,required=True)
    a.add_argument('--expected-class-pins',type=Path,required=True)
    args=a.parse_args()
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    root=args.root.resolve(strict=True)
    need(root!=ORIGINAL and not root.is_relative_to(ORIGINAL),'fresh independent replay root required')
    raw=args.recorded_receipt.read_bytes()
    need(len(raw)==5542 and hashlib.sha256(raw).hexdigest()==RECORDED_SHA,'exact recorded original compile argv required')
    original=json.loads(raw)
    need(original['schema']=='hepta.030.monitor-source-compile.v1' and original['passed'] is True
         and original['phone_operations']==0,'original compile did not pass')
    expected_names=['baseline','candidate','audit','javap-ProfileTaskPolicy$MonitorRead$Scope',
      'javap-BrokerProtocol$Config','javap-BrokerProtocol$Request','javap-BrokerProtocol$Receipts',
      'javap-BackgroundDisplayBroker$PublicPolicyFailureAudit']
    need([c['name'] for c in original['commands']]==expected_names,'unexpected original command cohort')
    out=root/'compile-r1';out.mkdir(exist_ok=False)
    report={'schema':'hepta.030.reconstructed-frontend-execution.v1','passed':False,
      'phone_operations':0,'original_inline_script_available':False,'new_reproduction_entry':pin(__file__),
      'original_command_receipt':pin(args.recorded_receipt),'commands':[],'historical_receipt_rewritten':False}
    try:
        for group in ('baseline-classes','candidate-classes','audit-classes'):(out/group).mkdir()
        for index,row in enumerate(original['commands']):
            need(row['returncode']==0 and row['stderr']=='','original command was not successful')
            argv=[s.replace(str(ORIGINAL),str(root)) for s in row['argv']]
            expected_tool=str(TC/'toolchain/jdk/bin'/('javac' if index<3 else 'java'))
            need(argv[0]==expected_tool and all(str(ORIGINAL) not in s for s in argv),'only original javac/javap commands permitted')
            c=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
            stdout=out/(row['name']+'.stdout');stderr=out/(row['name']+'.stderr')
            stdout.write_bytes(c.stdout);stderr.write_bytes(c.stderr)
            report['commands'].append({'name':row['name'],'argv':argv,'returncode':c.returncode,
              'stdout':pin(stdout),'stderr':pin(stderr),'timed_out':False})
            need(c.returncode==0 and c.stderr==b'','recorded frontend command failed: '+row['name'])
        expected=json.loads(args.expected_class_pins.read_bytes())['compiled_classes']
        inventories={}
        for group,rows in expected.items():
            observed=[{'path':str(p.relative_to(out)),**{k:pin(p)[k] for k in ('bytes','sha256')}}
                      for p in sorted((out/group).rglob('*.class'))]
            need(observed==rows,'frontend class byte mismatch: '+group)
            inventories[group]=observed
        need(set(expected)=={'baseline-classes','candidate-classes','audit-classes'},'exact three compile cohorts required')
        report.update(passed=True,compiled_class_pins=inventories,
                      compiled_class_count=sum(map(len,inventories.values())),
                      all_original_compiled_class_bytes_equal=True)
    except Exception as e:report.update(error_type=type(e).__name__,error=str(e))
    result=out/'RESULT.json';result.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':report['passed'],'result':pin(result),'error':report.get('error')}))
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
