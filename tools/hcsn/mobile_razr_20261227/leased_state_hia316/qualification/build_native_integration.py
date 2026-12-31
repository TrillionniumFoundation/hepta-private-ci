#!/usr/bin/env python3
"""Build the actual HIA316 fence into the frozen R2 owner, without device use."""
import argparse, ctypes, hashlib, json, os, pathlib, shutil, subprocess, sys, zipfile

R = pathlib.Path('/home/qq/hepta-razr-final-e20-20261229')
STATE = R/'hcsn-renewal-app-state-candidate-r2'
HIA = R/'hcsn-renewal-hia316-candidate-r1'
STAGED = R/'hcsn-renewal-app-integration-candidate-r1'
PINS = {
    STATE/'source/org/trillionnium/hepta/local/GeneralAppLeasedStemState.java': '239fe0ff1eb8d3d9fae2a54b24749afc0aff90b3cf0a94b0834e0027cc7d2a9e',
    STATE/'tests-r3/LeasedStemStateRegression.java': '68c1019fca2d75c5df66a4d09ef918f564d120e1421970952fac89a45b6ba017',
    STATE/'tests-r3/LeasedStemHostFactoryPort.java': 'fc1247eb464ddb54f4d69706e8b9cae13dc9793378748aacda329c3dc46d4162',
    STAGED/'source-r2/org/trillionnium/hepta/local/LeasedStemHiaGate.java': 'bafaff6e28fbac273adb9c65dd0f4cf42f8ad7e899c3b9514b0517d67e9bf455',
    HIA/'build_hia316_r3.py': '9b66a79a1c2d2a8784571a733b3777828102e7270b9f8f121f877c14c8a6f6b5',
    HIA/'android-source-r3/hia316_jni.c': 'ed6491e62788baedc2be9ffec1f56d79b2fdadea03767b23f9c0aa6e20304abf',
    HIA/'android-source-r3/hia_text.ld': '247414befc27cc7e3a5ee8f0486519adf3fd0f30e15abab08509b612028958ac',
    HIA/'android-r3/ARGV.json': '16cbc8cb420821345846e3b11a117de08b979d1a02266458c3299d3ebf7cdb42',
    pathlib.Path('/tmp/hepta-root021-final-e20-20261231/combined021-r1/build-r1/combined-app.jar'): '4deb2717dffc446b62c1548795231a70a702639b38528182fa6e93327979cfd5',
    R/'hcsn-renewal-gles-phone-head-r1/build-r1/leased-stem-gles-phone.jar': 'ea92a332c1f2405edbc35538231af3599e7e3fd0580b65b251a0704f77c381ff',
    R/'app-candidate013/deps/compiler/android.jar': 'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a',
    R/'app-candidate013/toolchain/jdk/bin/javac': '2822f40b3921f1e6b3ef873e62c1ed6137077e9c934b2bfd1bed165064424441',
}
PORT = r'''package org.trillionnium.hepta.local;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Test-only JNI port to the actual compiled x86 HIA program. Never packaged. */
final class LeasedStemNativeFencePort implements GeneralAppLeasedStemState.TensorFence {
    static { System.load(System.getProperty("hepta.hia316.host.library")); }
    static native long checkNative(byte[] bytes, int kind);
    final long[] calls = new long[6];
    int rejectKind = -1, passBeforeReject;
    long lastStatus;
    static byte[] pack(double[] values) {
        ByteBuffer b = ByteBuffer.allocate(values.length * 8).order(ByteOrder.LITTLE_ENDIAN);
        for (double value : values) b.putLong(Double.doubleToRawLongBits(value));
        return b.array();
    }
    public void require(double[] values, int kind) {
        byte[] raw = pack(values);
        // Controlled test-only input fault; the real compiled HIA must reject it.
        if (kind == rejectKind && passBeforeReject-- == 0) {
            ByteBuffer.wrap(raw).order(ByteOrder.LITTLE_ENDIAN).putLong(0, 0x7ff8000000000001L);
            rejectKind = -1;
        }
        calls[kind]++;
        lastStatus = checkNative(raw, kind);
        if (lastStatus != 0)
            throw new IllegalStateException("HOST_NATIVE_HIA_REFUSED_" + kind + "_" + lastStatus);
    }
}
'''
EXTRA_TESTS = r'''
    static void actualNativeFenceBoundaries()throws Exception{
        double[] candidate=new double[32];candidate[31]=1;
        double[][] valid={candidate,new double[316],new double[28],new double[28],new double[71],new double[32]};
        valid[5][0]=-1;
        for(int kind=0;kind<valid.length;kind++){
            byte[] raw=LeasedStemNativeFencePort.pack(valid[kind]);
            ok(LeasedStemNativeFencePort.checkNative(raw,kind)==0,"actual JNI/HIA accepts exact binary64 kind "+kind);
            ok(LeasedStemNativeFencePort.checkNative(Arrays.copyOf(raw,raw.length-1),kind)==2,
                    "actual JNI/HIA rejects short binary64 kind "+kind);
        }
        candidate[0]=-0.0;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(candidate),0)==5,
                "actual HIA rejects signed-zero neutral fact");
        valid[1][315]=-1e-12;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==0,
                "actual HIA retains exact R2 lower state tolerance");
        valid[1][315]=Math.nextDown(-1e-12);
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==4,
                "actual HIA rejects one-ULP below declared state tolerance");
        valid[1][315]=1+1e-12;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==0,
                "actual HIA retains exact R2 upper state tolerance");
        valid[1][315]=Math.nextUp(1+1e-12);
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==4,
                "actual HIA rejects one-ULP above declared state tolerance");
        valid[5][1]=-0.0;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[5]),5)==6,
                "actual HIA receipt contains exact positive-zero unused coordinates");
        ok(LeasedStemNativeFencePort.checkNative(new byte[2529],1)!=0,
                "actual JNI bounds oversized input before HIA memory access");
        try(Fixture f=new Fixture()){
            reject("production attach requires exact gate",()->GeneralAppLeasedStemState.attach(f.task,1000L,f.model,f.auth,null));
            java.io.File wrong=java.io.File.createTempFile("hia316-wrong-", ".so");
            try{
                Files.write(wrong.toPath(),new byte[]{0,1,2,3});
                reject("production native loader rejects unrelated artifact bytes",()->LeasedStemHiaGate.open(wrong));
            }finally{Files.deleteIfExists(wrong.toPath());}
            GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
            f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS);
            for(int kind=0;kind<6;kind++)ok(f.fence.calls[kind]>0,"owner actually executes native HIA kind "+kind);
        }
    }
    static void nativeFailureCannotCommit()throws Exception{
        for(int kind:new int[]{0,1,4,2,3}){
            try(Fixture f=new Fixture()){
                String before=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();
                f.fence.rejectKind=kind;f.fence.passBeforeReject=kind==1?1:0;
                final int k=kind;
                reject("actual HIA candidate boundary refusal kind "+k,()->f.candidate(r));
                ok(f.fence.lastStatus==3,"candidate failure came from actual native nonfinite fence "+k);
                ok(f.owner.stateSha().equals(before)&&f.owner.cursor()==0&&f.owner.commitCount()==0,
                        "HIA candidate refusal preserves exact committed bytes "+k);
                ok(f.denseCalls==(kind==0?0:11),"candidate HIA boundary runs at intended model edge "+k);
            }
        }
        for(int kind:new int[]{5,1,4,2,3}){
            try(Fixture f=new Fixture()){
                String before=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
                int count=f.denseCalls;f.fence.rejectKind=kind;f.fence.passBeforeReject=kind==1?1:0;
                final int k=kind;
                reject("actual HIA receipt boundary refusal kind "+k,
                        ()->f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS));
                ok(f.fence.lastStatus==3,"receipt failure came from actual native nonfinite fence "+k);
                ok(f.owner.retired()&&f.owner.stateSha().equals(before)&&f.owner.cursor()==0&&f.owner.commitCount()==0,
                        "HIA receipt refusal retires without partial state commit "+k);
                ok(f.denseCalls==count+(kind==5?0:11),"receipt HIA boundary runs at intended model edge "+k);
            }
        }
    }
'''
HOST_JNI = r'''#include <jni.h>
#include <stdint.h>
extern uint64_t hepta_hia_leased316_check(const uint8_t *, uint64_t, uint32_t);
JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_local_LeasedStemNativeFencePort_checkNative(
        JNIEnv *env, jclass type, jbyteArray input, jint kind) {
    (void)type;
    if (input == NULL) return (jlong)hepta_hia_leased316_check(NULL, 0, (uint32_t)kind);
    jsize n = (*env)->GetArrayLength(env, input);
    if (n > 2528) {
        const uint8_t unused = 0;
        return (jlong)hepta_hia_leased316_check(&unused, (uint64_t)n, (uint32_t)kind);
    }
    uint8_t bytes[2528];
    if (n) (*env)->GetByteArrayRegion(env, input, 0, n, (jbyte *)bytes);
    if ((*env)->ExceptionCheck(env)) return -1;
    return (jlong)hepta_hia_leased316_check(bytes, (uint64_t)n, (uint32_t)kind);
}
'''
def pin(path):
    path=pathlib.Path(path); raw=path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def replace_once(text, old, new):
    assert text.count(old)==1, ('unexpected source context', old[:120], text.count(old))
    return text.replace(old,new,1)
def write(path, text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='\n') as f: f.write(text)
def owner_source(original):
    s=replace_once(original, '    enum Fact {', '    /** Numeric validation only; never an authority, dispatcher, or state owner. */\n    interface TensorFence { void require(double[] values,int kind); }\n    enum Fact {')
    s=replace_once(s, 'private final LeasedStemPhoneGlesMixed model;private final Clock clock;',
                  'private final LeasedStemPhoneGlesMixed model;private final Clock clock;private final TensorFence fence;')
    s=replace_once(s, 'LeasedStemPhoneGlesMixed model,Authority authority)throws Exception{\n        return attachInternal(task,taskStarted,model,authority,REAL_CLOCK);',
                  'LeasedStemPhoneGlesMixed model,Authority authority,LeasedStemHiaGate gate)throws Exception{\n        need(gate!=null,"EXACT_HIA316_REQUIRED");gate.requireIdentity();\n        return attachInternal(task,taskStarted,model,authority,gate,REAL_CLOCK);')
    s=replace_once(s, '/** Private clock seam only; production has one Android elapsed clock. */',
                  '/** Private test seams only; production requires the pinned native gate and Android clock. */')
    s=replace_once(s, 'LeasedStemPhoneGlesMixed model,Authority authority,Clock clock)throws Exception{',
                  'LeasedStemPhoneGlesMixed model,Authority authority,TensorFence fence,Clock clock)throws Exception{')
    s=replace_once(s, 'task!=null&&model!=null&&authority!=null&&clock!=null&&taskStarted>=0',
                  'task!=null&&model!=null&&authority!=null&&fence!=null&&clock!=null&&taskStarted>=0')
    s=replace_once(s, 'new GeneralAppLeasedStemState(task,taskStarted,model,authority,clock)',
                  'new GeneralAppLeasedStemState(task,taskStarted,model,authority,fence,clock)')
    s=replace_once(s, 'LeasedStemPhoneGlesMixed model,Authority authority,Clock clock){',
                  'LeasedStemPhoneGlesMixed model,Authority authority,TensorFence fence,Clock clock){')
    s=replace_once(s, 'this.model=model;this.authority=authority;this.clock=clock;',
                  'this.model=model;this.authority=authority;this.fence=fence;this.clock=clock;')
    s=replace_once(s, '        LeasedStemPhoneGlesMixed.Result numeric=model.step(x,r.parent,elapsed,r.nanoDeadline);',
                  '        fence.require(x,0);validate(r.parent);\n        LeasedStemPhoneGlesMixed.Result numeric=model.step(x,r.parent,elapsed,r.nanoDeadline);')
    s=replace_once(s, '        LeasedStemPhoneGlesMixed.Result result=model.step(receiptInput,parent,elapsed,nano);',
                  '        fence.require(receiptInput,5);validate(parent);\n        LeasedStemPhoneGlesMixed.Result result=model.step(receiptInput,parent,elapsed,nano);')
    s=replace_once(s, '        finiteArray(r.phoneOutput(),28,"INDEPENDENT_PHONE_READOUT28");',
                  '        finiteArray(r.phoneOutput(),28,"INDEPENDENT_PHONE_READOUT28");\n        fence.require(r.features(),4);fence.require(r.output(),2);fence.require(r.phoneOutput(),3);')
    s=replace_once(s, '        for(double x:p)need(finite(x)&&x>=-1e-12&&x<=1+1e-12,"STATE316_FINITE_BOX");',
                  '        for(double x:p)need(finite(x)&&x>=-1e-12&&x<=1+1e-12,"STATE316_FINITE_BOX");\n        fence.require(p,1);')
    # Freeze all original authority/evidence declarations and exact state advancement.
    def region(text,start,end): return text.split(start,1)[1].split(end,1)[0]
    for start,end in [('    interface Authority {','    private interface Clock'),
                      ('    private void requireAdvance(', '    private static void finiteArray(')]:
        assert region(original,start,end)==region(s,start,end), 'non-numeric contract changed'
    return s

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=pathlib.Path,required=True)
    parser.add_argument('--materialize-only',action='store_true')
    args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=False)
    for path,sha in PINS.items(): assert pin(path)['sha256']==sha,(path,pin(path))
    original=(STATE/'source/org/trillionnium/hepta/local/GeneralAppLeasedStemState.java').read_text()
    owner=owner_source(original)
    src=out/'source/org/trillionnium/hepta/local'
    write(src/'GeneralAppLeasedStemState.java',owner)
    write(src/'LeasedStemHiaGate.java',(STAGED/'source-r2/org/trillionnium/hepta/local/LeasedStemHiaGate.java').read_text())
    tests=out/'tests'
    regression=(STATE/'tests-r3/LeasedStemStateRegression.java').read_text()
    regression=replace_once(regression,'final GeneralAppLeasedStemState owner;final Authority auth=new Authority(this);',
                            'final GeneralAppLeasedStemState owner;final Authority auth=new Authority(this);\n        final LeasedStemNativeFencePort fence=new LeasedStemNativeFencePort();')
    regression=replace_once(regression,'long.class,LeasedStemPhoneGlesMixed.class,GeneralAppLeasedStemState.Authority.class,clock);',
                            'long.class,LeasedStemPhoneGlesMixed.class,GeneralAppLeasedStemState.Authority.class,GeneralAppLeasedStemState.TensorFence.class,clock);')
    regression=replace_once(regression,'attach.invoke(null,task,1000L,model,auth,clk)',
                            'attach.invoke(null,task,1000L,model,auth,fence,clk)')
    regression=replace_once(regression,'    public static void main(String[] args)throws Exception{',EXTRA_TESTS+'\n    public static void main(String[] args)throws Exception{')
    regression=replace_once(regression,'continuousAndCancellation();retiredTaskCannotRestart();}',
                            'continuousAndCancellation();retiredTaskCannotRestart();actualNativeFenceBoundaries();nativeFailureCannotCommit();}')
    regression=regression.replace('HOST actual classes with explicitly synthetic dense and live-authority ports',
                                  'HOST actual classes and native HIA with synthetic dense and live-authority ports')
    write(tests/'LeasedStemStateRegression.java',regression)
    write(tests/'LeasedStemHostFactoryPort.java',(STATE/'tests-r3/LeasedStemHostFactoryPort.java').read_text())
    write(tests/'LeasedStemNativeFencePort.java',PORT)
    write(tests/'host_hia316_jni.c',HOST_JNI)
    import difflib
    write(out/'STATE-OWNER.patch',''.join(difflib.unified_diff(original.splitlines(True),owner.splitlines(True),
        fromfile='frozen-r2/GeneralAppLeasedStemState.java',tofile='hia316-integrated/GeneralAppLeasedStemState.java')))
    write(out/'INPUTS.json',json.dumps({'schema':'hepta.hia316-integration-inputs.v1',
        'inputs':[pin(p) for p in PINS], 'script':pin(__file__),
        'authority_and_evidence_declarations_unchanged':True,
        'state_advance_contract_unchanged':True,'phone_operations':0},indent=2)+'\n')
    if args.materialize_only:
        print(json.dumps({'materialized':str(out)}));return
    runs=[]
    def run(name,argv,env=None,timeout=240):
        result=subprocess.run([str(x) for x in argv],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,timeout=timeout)
        log=out/(name+'.log');log.write_bytes(result.stdout)
        row={'name':name,'argv':[str(x) for x in argv],'exit_code':result.returncode,'log':pin(log)}
        runs.append(row)
        print(json.dumps({'run':name,'exit_code':result.returncode,'log':str(log)}),flush=True)
        if result.returncode: raise RuntimeError('build or qualification failed: '+name)
        return result
    env=dict(os.environ,HEPTA_HIA_UPSTREAM=str(HIA/'compiler632'),PYTHONDONTWRITEBYTECODE='1')
    run('build-hia',[sys.executable,HIA/'build_hia316_r3.py','--out',out/'native-hia'],env=env)
    hia=json.loads((out/'native-hia/SUMMARY.json').read_text())
    assert hia['pass'] and hia['core_sha256']=='8c4440202770c65f3bfa38f2eeb2054a5eefd6a40cbdb4bf3cb4cccdcae21b6e'
    android=out/'android';android.mkdir()
    argv=json.loads((HIA/'android-r3/ARGV.json').read_text())
    argv=[str(out/'native-hia/leased316.aarch64.o') if x==str(HIA/'build-r6/leased316.aarch64.o') else
          str(android/'libhepta_hia_leased316.so') if x==str(HIA/'android-r3/libhepta_hia_leased316.so') else x for x in argv]
    run('build-android-jni',argv)
    assert pin(android/'libhepta_hia_leased316.so')['sha256']=='3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96'
    base=pathlib.Path('/tmp/hepta-root021-final-e20-20261231/combined021-r1/build-r1/combined-app.jar')
    backend=R/'hcsn-renewal-gles-phone-head-r1/build-r1/leased-stem-gles-phone.jar'
    api=R/'app-candidate013/deps/compiler/android.jar'
    jdk=R/'app-candidate013/toolchain/jdk'
    cp=':'.join(map(str,[base,backend,api]))
    for name,opts in [('java8',['--release','8']),('android-java',['-source','8','-target','8','-bootclasspath',api])]:
        classes=out/name;classes.mkdir()
        run(name,[jdk/'bin/javac',*opts,'-encoding','UTF-8','-classpath',cp,'-d',classes,*sorted(src.glob('*.java'))])
    jar=out/'leased-state-owner-hia316.jar'
    with zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted((out/'android-java').rglob('*.class')):
            rel=f.relative_to(out/'android-java').as_posix()
            assert rel.startswith(('org/trillionnium/hepta/local/GeneralAppLeasedStemState',
                                   'org/trillionnium/hepta/local/LeasedStemHiaGate'))
            info=zipfile.ZipInfo(rel,(2026,12,31,0,0,0));info.external_attr=0o100600<<16;info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,f.read_bytes())
    host=out/'host';host.mkdir()
    cc=shutil.which('cc');assert cc,'host C compiler needed for test-only JNI transport'
    run('build-host-jni',[cc,'-std=c11','-O2','-Wall','-Wextra','-Werror','-fPIC','-shared',
        '-I'+str(jdk/'include'),'-I'+str(jdk/'include/linux'),tests/'host_hia316_jni.c',
        out/'native-hia/leased316.host.so','-o',host/'libhia316_test_jni.so'])
    classes=host/'classes';classes.mkdir()
    testcp=':'.join(map(str,[jar,base,backend,api]))
    run('tests-javac',[jdk/'bin/javac','--release','8','-encoding','UTF-8','-classpath',testcp,'-d',classes,*sorted(tests.glob('*.java'))])
    result=run('tests-native-java',[jdk/'bin/java','-Dhepta.hia316.host.library='+str(host/'libhia316_test_jni.so'),
        '-cp',str(classes)+':'+testcp,'org.trillionnium.hepta.local.LeasedStemStateRegression',
        R/'hcsn-renewal-phone-port-r1/reference-r1/leased-stem-java-f64.bin',
        R/'hcsn-renewal-masked-readout-candidate-r2/experiment-r1/phone-readout-edited.f32le'])
    behavior=json.loads(result.stdout);assert behavior['pass']
    report={'schema':'hepta.hia316-state-owner-native-integration.v1','pass':True,
        'scope':'Actual Android HIA JNI and Java component build; host native HIA executes inside actual state-owner contract tests. Dense and live Authority are synthetic host test ports.',
        'inputs':json.loads((out/'INPUTS.json').read_text()),'runs':runs,
        'component':pin(jar),'android_library':pin(android/'libhepta_hia_leased316.so'),
        'source':[pin(x) for x in sorted(src.glob('*.java'))],'state_patch':pin(out/'STATE-OWNER.patch'),
        'native_hia_build':pin(out/'native-hia/SUMMARY.json'),'native_hia_check_count':hia['check_count'],
        'behavior':behavior,'behavior_check_count':len(behavior['checks']),
        'phone_operations':0,'android_executed':False,'production_modified':False,
        'input_authority':False,'live_authority_implemented':False,'runtime_profile_adopted':False,
        'remaining':['Original workflow live Authority implementation','Runtime profile and original App lifecycle consumption',
                     'Signed APK packaging and actual Android loaded-code validation','Real background app/device qualification']}
    write(out/'RESULT.json',json.dumps(report,indent=2)+'\n')
    print(json.dumps({'pass':True,'result':pin(out/'RESULT.json'),'component':pin(jar),
                     'android_library':pin(android/'libhepta_hia_leased316.so'),
                     'checks':len(behavior['checks']),'native_hia_checks':hia['check_count']}))
if __name__=='__main__':main()
