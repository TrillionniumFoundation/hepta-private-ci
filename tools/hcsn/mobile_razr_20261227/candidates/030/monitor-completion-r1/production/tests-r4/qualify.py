#!/usr/bin/env python3
import hashlib,json,pathlib,subprocess,sys
ROOT=pathlib.Path(__file__).resolve().parent.parent
OUT=ROOT/'test-r4'
TC=pathlib.Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
ACTUAL=pathlib.Path('/home/qq/hepta-razr-daf91a-20261231/release022/product029-flight-async-r1/build-r1/hepta-029-classes.jar')
def pin(p):
    p=pathlib.Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    OUT.mkdir(exist_ok=False);result={'schema':'hepta.030.monitor-completion-actual-regression.v1','passed':False,'phone_operations':0,'production_recompiled':False,'commands':[]}
    def run(name,argv):
        c=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
        a=OUT/(name+'.stdout');b=OUT/(name+'.stderr');a.write_bytes(c.stdout);b.write_bytes(c.stderr)
        result['commands'].append({'name':name,'argv':argv,'returncode':c.returncode,'stdout':pin(a),'stderr':pin(b),'timed_out':False})
        if c.returncode:raise RuntimeError(name+': '+c.stderr.decode(errors='replace')[-1800:])
        return c.stdout
    try:
        candidate=ROOT/'overlay-r3/hepta-actual029-monitor-completion-candidate.jar';proof=ROOT/'overlay-r3/OVERLAY-PROOF.json';donor=ROOT/'overlay-r3/hepta030-monitor-completion-four-classes.jar'
        assert pin(ACTUAL)['sha256']=='92da1ebad495f51325fa10a629474bb04abfd85e753b7ebf16d75eca12885183'
        assert pin(candidate)['sha256']=='f823863667e25bb66c98ed48f1cdb1e6f407fe95118fb960614e238d259f9dcc'
        assert pin(donor)['sha256']=='23f99b6339ec160bece108689e21f10ded3a82a65bbe7e0daca4f4fac3ccdbfa'
        p=json.loads(proof.read_text());assert p['passed'] and p['candidate']=={k:pin(candidate)[k] for k in ('bytes','sha256')}
        result.update(actual029=pin(ACTUAL),candidate=pin(candidate),donor=pin(donor),overlay_proof=pin(proof))
        classes=OUT/'classes';classes.mkdir();android=str(TC/'deps/compiler/android.jar');java=str(TC/'toolchain/jdk/bin/java');javac=str(TC/'toolchain/jdk/bin/javac')
        source=ROOT/'tests-r4/org/trillionnium/hepta/background/MonitorCompletionTest.java';result['test_source']=pin(source)
        run('compile-tests',[javac,'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-classpath',str(candidate)+':'+android,'-d',str(classes),str(source)])
        fixture=[str(ROOT/'fixtures/TARGET-WIRE.txt'),str(ROOT/'fixtures/SCOPE-WIRE.txt')]
        result['baseline']=json.loads(run('baseline-f1',[java,'-Xverify:all','-cp',str(classes)+':'+str(ACTUAL)+':'+str(ROOT/'compile-r1/candidate-classes')+':'+android,'org.trillionnium.hepta.background.MonitorCompletionTest','baseline']+fixture))
        result['fixed']=json.loads(run('fixed-regression',[java,'-Xverify:all','-cp',str(classes)+':'+str(candidate)+':'+android,'org.trillionnium.hepta.background.MonitorCompletionTest','fixed']+fixture))
        result['passed']=True
    except Exception as e:result['error']=type(e).__name__+': '+str(e)
    (OUT/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'passed':result['passed'],'error':result.get('error'),'result':pin(OUT/'RESULT.json'),'baseline':result.get('baseline'),'fixed':result.get('fixed')},ensure_ascii=False))
    return 0 if result['passed'] else 1
if __name__=='__main__':sys.exit(main())
