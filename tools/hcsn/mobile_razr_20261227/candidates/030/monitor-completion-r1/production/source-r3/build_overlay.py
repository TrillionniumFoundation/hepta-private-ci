#!/usr/bin/env python3
"""HOST-only reproduction and exact-method merge; no adb/phone/network tools."""
import hashlib
import json
import pathlib
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parent.parent
OUT=ROOT/'overlay-r3'
ACTUAL=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product029-flight-async-r1/build-r1/hepta-029-classes.jar')
TC=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
JAVA=str(TC/'toolchain/jdk/bin/java')
JAVAC=str(TC/'toolchain/jdk/bin/javac')
ANDROID=str(TC/'deps/compiler/android.jar')
EXPORTS=[f'--add-exports=java.base/jdk.internal.org.objectweb.asm{x}=ALL-UNNAMED' for x in ('','.tree','.util')]

def pin(path):
    p=pathlib.Path(path);b=p.read_bytes()
    return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    OUT.mkdir(exist_ok=False)
    result={'schema':'hepta.030.monitor-completion-overlay-host-build.v1','passed':False,'phone_operations':0,
            'new_foundation_capability_claimed':False,'actual029':pin(ACTUAL),'commands':[]}
    def run(name,argv,timeout=100):
        c=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
        stdout=OUT/(name+'.stdout');stderr=OUT/(name+'.stderr');stdout.write_bytes(c.stdout);stderr.write_bytes(c.stderr)
        result['commands'].append({'name':name,'argv':argv,'returncode':c.returncode,'stdout':pin(stdout),'stderr':pin(stderr),'timed_out':False})
        if c.returncode!=0:raise RuntimeError(f'{name} exited {c.returncode}: '+c.stderr.decode(errors='replace')[-1200:])
        return c.stdout
    try:
        assert result['actual029']['sha256']=='92da1ebad495f51325fa10a629474bb04abfd85e753b7ebf16d75eca12885183'
        base=ROOT/'compile-r1'
        previous=json.loads((base/'RESULT.json').read_text());assert previous['passed']
        audit=(ROOT/'donor_stub/org/trillionnium/hepta/background/BackgroundDisplayBroker.java').read_text()
        added='''            if(completedRequestMonitorDiscards>0){
                out.put("completed_request_monitor_discard_count",completedRequestMonitorDiscards);
                out.put("last_completed_request_monitor_discard",lastCompletedRequestMonitorDiscard);
            }
'''
        assert audit.count(added)==1
        baseline_source=OUT/'audit-baseline-source/org/trillionnium/hepta/background/BackgroundDisplayBroker.java'
        baseline_source.parent.mkdir(parents=True);baseline_source.write_text(audit.replace(added,''))
        audit_classes=OUT/'audit-baseline-classes';audit_classes.mkdir()
        run('compile-audit-baseline',[JAVAC,'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-classpath',str(ACTUAL)+':'+ANDROID,'-d',str(audit_classes),str(baseline_source)])
        tools=OUT/'tool-classes';tools.mkdir()
        run('compile-overlay-tool',[JAVAC]+EXPORTS+['-encoding','UTF-8','-d',str(tools),str(ROOT/'source-r3/ApplyMonitorCompletionOverlay.java')])
        candidate=OUT/'hepta-actual029-monitor-completion-candidate.jar'
        proof=OUT/'OVERLAY-PROOF.json'
        run('apply-exact-029-overlay',[JAVA]+EXPORTS+['-cp',str(tools),'ApplyMonitorCompletionOverlay',str(ACTUAL),str(base/'baseline-classes'),str(base/'candidate-classes'),str(audit_classes),str(base/'audit-classes'),ANDROID,str(candidate),str(proof)])
        tests=OUT/'test-classes';tests.mkdir()
        run('compile-actual-tests',[JAVAC,'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-classpath',str(candidate)+':'+ANDROID,'-d',str(tests),str(ROOT/'tests/org/trillionnium/hepta/background/MonitorCompletionTest.java')])
        fixture_args=[str(ROOT/'fixtures/TARGET-WIRE.txt'),str(ROOT/'fixtures/SCOPE-WIRE.txt')]
        before=run('baseline-f1-reproduction',[JAVA,'-Xverify:all','-cp',str(tests)+':'+str(ACTUAL)+':'+str(base/'candidate-classes')+':'+ANDROID,'org.trillionnium.hepta.background.MonitorCompletionTest','baseline']+fixture_args)
        after=run('fixed-actual-regression',[JAVA,'-Xverify:all','-cp',str(tests)+':'+str(candidate)+':'+ANDROID,'org.trillionnium.hepta.background.MonitorCompletionTest','fixed']+fixture_args)
        result['baseline']=json.loads(before);result['fixed']=json.loads(after)
        result['proof']=pin(proof);result['candidate_jar']=pin(candidate);result['donor_jar']=pin(OUT/'hepta030-monitor-completion-four-classes.jar')
        result['test_only_fixtures_not_packaged']=True;result['passed']=True
    except Exception as e:
        result['error']=type(e).__name__+': '+str(e)
    finally:
        path=OUT/'RESULT.json';path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'passed':result['passed'],'error':result.get('error'),'result':pin(path),'baseline':result.get('baseline'),'fixed':result.get('fixed')},ensure_ascii=False))
    return 0 if result['passed'] else 1

if __name__=='__main__':sys.exit(main())
