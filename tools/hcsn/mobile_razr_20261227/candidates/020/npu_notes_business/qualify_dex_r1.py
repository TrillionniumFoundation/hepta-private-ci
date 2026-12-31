#!/usr/bin/env python3
import hashlib,importlib.util,json,subprocess,sys,zipfile
from pathlib import Path
R=Path('/home/qq/hepta-razr-final-e20-20261229');C=R/'npu020-business-candidate-r1';O=C/'qualification-dex-r1'
CFG={"tools":{"aapt2":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/android-14/aapt2","sha256":"760aa057e89e3940c3e944e6bec61eda864ade42fd9c0a3113735e329657705f"},"android_jar":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/android.jar","sha256":"d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a"},"base_apk":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/baseline/hepta008-unsigned.apk","sha256":"85fb18071a6cfa8ab414b897f1799d1d130fbfea356b65da5975092c43abf3c3"},"base_jar":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/baseline/compiled-app008.jar","sha256":"5c3d5992615d98dc730d637c69a415f278592ed350fbbbd0849e2ff0c367c45e"},"base_manifest":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/baseline/AndroidManifest.xml","sha256":"6611545b1c3efea94c53332794be5d2318aaaffd391ac234460788148f8b94fd"},"base_resources":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/baseline/resources.zip","sha256":"b68d9c4a9f23387a3be9808c86e369508783dbb9f41793fc1213d68d631bd677"},"d8_jar":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/d8.jar","sha256":"d43c8a94c9b1f1da1a7cc49c32b81e8cee1708b37ee8b530a81a0688222b42c0"},"java":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/java","sha256":"c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f"},"javac":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/javac","sha256":"2822f40b3921f1e6b3ef873e62c1ed6137077e9c934b2bfd1bed165064424441"},"zipalign":{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/android-14/zipalign","sha256":"f3d6af57b3fed5759de2b6dd9c8cc8ecd16d4b35a2c363d7250a7bb0cd97a089"}},"deps":[{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/kotlin-stdlib-2.1.0.jar","sha256":"d6f91b7b0f306cca299fec74fb7c34e4874d6f5ec5b925a0b4de21901e119c3f"},{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/annotations-23.0.0.jar","sha256":"7b0f19724082cbfcbc66e5abea2b9bc92cf08a1ea11e191933ed43801eb3cd05"},{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/onnxruntime-android-1.21.1.jar","sha256":"17e9e4867d2f71260fc1fba17f6e6e448dc56a8a8f737977c102058f6043f5c6"},{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/compile-only-window-infos.jar","sha256":"ee67cdc43b1991a536271a920392fc845c3fbcab7763875626bf18dffaee188d"},{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/ocr-dex-derived-host-only.jar","sha256":"3aa925ddc9264cccb05d0aba3bfbf8cb594d8c64d3683b80ade7112b2492bba1"},{"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate013/deps/compiler/opencv-dex-derived-host-only.jar","sha256":"82b9ed5bbe377a42cf771456753f2f03e0561edfc81b61b43fb7df87a0a5b3f7"}],"closure":{"bytes":10817,"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py","sha256":"55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847"},"scanner":{"bytes":14404,"path":"/home/qq/hepta-razr-final-e20-20261229/app-candidate016/checks/scan_json_abi.py","sha256":"6d2ea48a0bb14da32e5336040aec53a90a16035a72edefe07db0a1db059a23b6"}}
J=C/'build-r4/compiled-app.jar';JS='6c3bd9f14d3bcceeded5e7d9821b534abbe960b788bf6f4882ea3727b926b312'
P=R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar';PS='1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65'
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=Path(p).read_bytes();return dict(path=str(p),bytes=len(b),sha256=sha(b))
def check(r):
 p=Path(r['path']);assert p.is_absolute() and p.resolve()==p and p.is_file() and p.stat().st_nlink==1
 assert sha(p.read_bytes())==r['sha256'];return p
def save(n,v):
 with (O/n).open('x') as f:json.dump(v,f,indent=2);f.write('\n')
def run(n,a):
 save(n+'.ARGV.json',list(map(str,a)))
 p=subprocess.run(list(map(str,a)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
 (O/(n+'.stdout')).write_bytes(p.stdout);(O/(n+'.stderr')).write_bytes(p.stderr)
 assert p.returncode==0,(n,p.returncode,p.stderr[-2000:])
 return p
O.mkdir(exist_ok=False);result=dict(schema='hepta020.actual-jar-dex-closure.v1',passed=False,actual_jar=pin(J),parent_jar=pin(P),phone_operations=0,installable_apk_created=False)
try:
 assert result['actual_jar']['sha256']==JS and result['parent_jar']['sha256']==PS
 T={k:check(v) for k,v in CFG['tools'].items() if k in ('java','android_jar','d8_jar')}
 deps=[check(v) for v in CFG['deps']]
 scanner=check(CFG['scanner']);closuremod=check(CFG['closure'])
 run('json-jar',[sys.executable,'-I','-B',scanner,'--android-jar',T['android_jar'],'--android-sha',CFG['tools']['android_jar']['sha256'],'--jar',J,'--jar-sha',JS,'--baseline',P,'--baseline-sha',PS,'--report',O/'JSON-ABI-JAR.json','--compact'])
 j=json.loads((O/'JSON-ABI-JAR.json').read_text());assert j['passed'] and j['candidate']['passed']
 dex=O/'dex';dex.mkdir();a=[T['java'],'-Xmx768m','-cp',T['d8_jar'],'com.android.tools.r8.D8','--release','--min-api','30','--lib',T['android_jar'],'--output',dex]
 for d in deps:a+=['--classpath',d]
 run('d8',a+[J]);assert sorted(p.name for p in dex.glob('*.dex'))==['classes.dex']
 container=O/'dex-evidence-container.zip'
 with zipfile.ZipFile(container,'x',zipfile.ZIP_DEFLATED) as z:
  i=zipfile.ZipInfo('classes.dex',(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,(dex/'classes.dex').read_bytes())
 spec=importlib.util.spec_from_file_location('hepta020_exact_closure',closuremod);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
 closurepath=C/'qualification-abi-r2/SYNTHETIC-CLOSURE.json';assert pin(closurepath)['sha256']=='a4c9513c8f40ee9e905caedbafb691cb5ecd16962cfaaabbd88790da14b5460a'
 proof=m.verify_apk(container,json.loads(closurepath.read_text()));assert proof['pass'] and not proof['unresolved_accessor_ids'];save('DEX-CLOSURE.json',proof)
 run('json-dex',[sys.executable,'-I','-B',scanner,'--android-jar',T['android_jar'],'--android-sha',CFG['tools']['android_jar']['sha256'],'--jar',J,'--jar-sha',JS,'--baseline',P,'--baseline-sha',PS,'--apk',container,'--apk-sha',pin(container)['sha256'],'--report',O/'JSON-ABI-DEX.json','--compact'])
 jd=json.loads((O/'JSON-ABI-DEX.json').read_text());assert jd['passed'] and jd['apk']['passed']
 result.update(passed=True,dex=pin(dex/'classes.dex'),dex_closure=pin(O/'DEX-CLOSURE.json'),json_abi_jar=pin(O/'JSON-ABI-JAR.json'),json_abi_dex=pin(O/'JSON-ABI-DEX.json'),unresolved_accessor_ids=0,inputs=CFG)
except Exception as e:result['error']=str(e)
save('RESULT.json',result);print(json.dumps(result));sys.exit(0 if result['passed'] else 2)
