#!/usr/bin/env python3
"""Recompile three frozen original sources for byte identity; HOST only."""
import hashlib,json,os,stat,subprocess,tarfile,time,zipfile
from pathlib import Path
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
OUT=R/'continuation028-original-source-lineage-a1'
ARCHIVE=R/'continuation028-original-source-lineage-a1.tar.xz'
JAR=R/'package026-candidate-r1/compiled-app.jar'
CURRENT=R/'continuation028-java-build-r6/hepta-027-classes.jar'
T=Path('/home/qq/hepta-razr-final-e20-20261229/app-candidate013')
JAVA=T/'toolchain/jdk/bin/java';ANDROID=T/'deps/compiler/android.jar'
SOURCE=Path('/home/qq/hepta-razr-final-e20-20261229/source-coldbuild020-r1/source/src')
SOURCES=(('org/trillionnium/hepta/local/LocalModelImport',17794,'f5ad0146676c19ebd2547eb69c6617936532c7480797d79ee9ca58a929bc4b02'),
 ('org/trillionnium/hepta/background/PublicProfileRecentHistory',221306,'2fd4d44b3a47273ea2aac9ee9222174e3872d9d8db683118bcc92592ec403090'),
 ('org/trillionnium/hepta/background/PublicOwnGroupPhysicalReader',40210,'a50ff6588faede83f30bfa3d7271bcd189e27d5d37b1bb8d9b689e9927ea7572'))
PINS={JAR:(8343561,'860d6402e95fa6de28ab1eaa8920c7c3d9541521663afc017ac9318b699cec91'),
 CURRENT:(8339718,'eaf20805756393237e3ea4f7bf63b92552cf2997a3b6259e5dbdea518fb486a4'),
 JAVA:(16320,'c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f'),
 ANDROID:(27768026,'d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')}
def need(ok,code):
    if not ok:raise ValueError(code)
def read(path,cap=4*1024*1024,pin=None):
    path=Path(path);need(path.is_absolute() and path.resolve(strict=True)==path,'CANONICAL_INPUT')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'REGULAR_BOUNDED_INPUT')
        parts=[]
        while True:
            value=os.read(fd,1024*1024)
            if not value:break
            parts.append(value)
        b=os.fstat(fd);need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'INPUT_CHANGED')
    finally:os.close(fd)
    value=b''.join(parts);need(pin is None or (len(value),hashlib.sha256(value).hexdigest())==pin,'INPUT_PIN_MISMATCH');return value
def ref(path,data):return {'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
def family(z,prefix):
    names=z.namelist();need(len(names)==len(set(names)),'UNIQUE_JAR_MEMBERS')
    return {n:z.read(n) for n in names if n==prefix+'.class' or n.startswith(prefix+'$') and n.endswith('.class')}
def main():
    originals={p:read(p,n,(n,digest)) for p,(n,digest) in PINS.items()}
    for rel in ('release','lib/modules','lib/ct.sym'):
        path=JAVA.parent.parent/rel;originals[path]=read(path,512*1024*1024)
    need(hashlib.sha256(originals[JAVA.parent.parent/'lib/ct.sym']).hexdigest()=='13f5f941be19378cb22569fed3c472e71d4761ccf08bfeaecb713d9f5759c50e','JDK_RELEASE_SYMBOLS_PIN')
    for prefix,n,digest in SOURCES:
        path=SOURCE/(prefix+'.java');originals[path]=read(path,n,(n,digest))
    need(R.resolve(strict=True)==R and not OUT.exists() and not ARCHIVE.exists(),'FRESH_OUTPUT')
    OUT.mkdir(mode=0o700);(OUT/'commands').mkdir();(OUT/'empty-sourcepath').mkdir()
    report={'schema':'hepta.original-source-class-byte-identity.v1','passed':False,'scope':'HOST_ORIGINAL_SOURCE_COMPILATION',
       'phone_operations':0,'production_jar_modified':False,'app_code_executed':False,
       'inputs':[ref(p,b) for p,b in originals.items()],'families':[],'commands':[]}
    try:
        with zipfile.ZipFile(JAR) as original,zipfile.ZipFile(CURRENT) as current:
            for prefix,n,digest in SOURCES:
                name=prefix.rsplit('/',1)[-1];directory=OUT/name;directory.mkdir();classes=directory/'classes';classes.mkdir()
                source=directory/(name+'.java');source.write_bytes(originals[SOURCE/(prefix+'.java')])
                argv=[str(JAVA),'-m','jdk.compiler/com.sun.tools.javac.Main','--release','8','-encoding','UTF-8',
                    '-proc:none','-implicit:none','-sourcepath',str(OUT/'empty-sourcepath'),'-classpath',str(ANDROID)+os.pathsep+str(JAR),'-d',str(classes),str(source)]
                so,se=OUT/'commands'/(name+'.stdout'),OUT/'commands'/(name+'.stderr');began=time.monotonic_ns();timed_out=False
                with so.open('wb') as a,se.open('wb') as b:
                    try:code=subprocess.run(argv,cwd=OUT,env={'PATH':'/usr/bin:/bin','LANG':'C','LC_ALL':'C'},stdin=subprocess.DEVNULL,stdout=a,stderr=b,timeout=40,check=False).returncode
                    except subprocess.TimeoutExpired:code=None;timed_out=True
                report['commands'].append({'argv':argv,'returncode':code,'timed_out':timed_out,'duration_ns':time.monotonic_ns()-began,'stdout':ref(so,read(so)),'stderr':ref(se,read(se))})
                old,actual=family(original,prefix),family(current,prefix)
                generated={str(p.relative_to(classes)):read(p) for p in classes.rglob('*.class')}
                passed=code==0 and not timed_out and bool(old) and old==actual==generated
                report['families'].append({'prefix':prefix,'source':ref(source,read(source)),'command_passed':code==0 and not timed_out,
                    'original_and_actual027_bytes_identical':old==actual,'generated_names_exact':set(old)==set(generated),
                    'all_generated_class_bytes_identical':old==generated,'passed':passed,
                    'classes':[{'name':key,'original_bytes':len(old.get(key,b'')),'original_sha256':hashlib.sha256(old.get(key,b'')).hexdigest(),
                        'generated_bytes':len(generated.get(key,b'')),'generated_sha256':hashlib.sha256(generated.get(key,b'')).hexdigest(),
                        'byte_identical':old.get(key)==generated.get(key)} for key in sorted(set(old)|set(generated))]})
        report['passed']=all(x['passed'] for x in report['families']) and len(report['families'])==len(SOURCES)
    except Exception as error:report['failure']=type(error).__name__+': '+str(error)
    finally:
        for path,data in originals.items():read(path,max(len(data),1),(len(data),hashlib.sha256(data).hexdigest()))
        report['original_inputs_unchanged']=True;result=OUT/'RESULT.json';result.write_bytes(encoded(report))
        index=[ref(path,read(path,8*1024*1024)) for path in sorted(OUT.rglob('*')) if path.is_file()];(OUT/'INDEX.json').write_bytes(encoded(index))
        with tarfile.open(ARCHIVE,'x:xz',format=tarfile.PAX_FORMAT) as archive:
            for path in sorted(OUT.rglob('*')):
                if path.is_file():archive.add(path,arcname=str(path.relative_to(OUT)),recursive=False)
        print(json.dumps({'passed':report['passed'],'families':[{'prefix':x['prefix'],'passed':x['passed'],'classes':len(x['classes'])} for x in report['families']],
            'result':ref(result,read(result)),'archive':ref(ARCHIVE,read(ARCHIVE)),'phone_operations':0},sort_keys=True))
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
