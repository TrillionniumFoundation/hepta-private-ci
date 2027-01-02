#!/usr/bin/env python3
"""Rebuild the fifteen qualified032 entries from readable source in a fresh HOST directory.
No phone, signing key, network, fixture, or Git operation is performed.
"""
import argparse,copy,hashlib,json,subprocess,sys,time,zipfile
from pathlib import Path

def need(ok,why):
    if not ok: raise RuntimeError(why)
def pin(p):
    raw=p.read_bytes()
    return {'path':str(p),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def check(row):
    p=Path(row['path']);got=pin(p)
    need(all(got[k]==row[k] for k in ('path','bytes','sha256')),'pinned input differs: '+str(p))
    return p
def write(p,raw):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as stream:stream.write(raw)
def encoded(v):return (json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def entries(p):
    with zipfile.ZipFile(p) as z:
        need(len(z.namelist())==len(set(z.namelist())),'duplicate class entry')
        return {n:z.read(n) for n in z.namelist()}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publication',required=True,type=Path)
    parser.add_argument('--inputs-sha256',required=True)
    parser.add_argument('--out',required=True,type=Path)
    a=parser.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    manifest=a.publication/'REPRODUCTION-INPUTS.json';need(pin(manifest)['sha256']==a.inputs_sha256,'reviewed source input manifest')
    m=json.loads(manifest.read_bytes());need(m['schema']=='hepta.032.readable-source-rebuild-inputs.v1','exact source manifest schema')
    sources={}
    for r in m['sources']:
        p=a.publication/r['relative_path']
        check({'path':str(p),'bytes':r['bytes'],'sha256':r['sha256']});sources[r['relative_path']]=p
    dep={k:check(v) for k,v in m['dependencies'].items()}
    need(a.out.is_absolute() and not a.out.exists() and a.out.parent.resolve()==a.out.parent,'fresh canonical output required')
    a.out.mkdir();commands=[]
    report={'schema':'hepta.032.readable-source-reproduction.v1','passed':False,'phone_operations':0,'git_operations':0,'network_operations':0,'fixtures_compiled':False,'source_inputs':pin(manifest)}
    def run(name,argv):
        argv=[str(x) for x in argv];started=time.monotonic()
        r=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
        so=a.out/'commands'/(name+'.stdout');se=a.out/'commands'/(name+'.stderr')
        write(so,r.stdout);write(se,r.stderr)
        commands.append({'name':name,'argv':argv,'exit_code':r.returncode,'seconds':time.monotonic()-started,'stdout':pin(so),'stderr':pin(se)})
        need(r.returncode==0,'source reconstruction failed: '+name)
    try:
        parent=dep['actual031'];java=dep['java'];javac=dep['javac']
        def source_group(prefix):
            return [sources[n] for n in sorted(sources) if n.startswith(prefix+'/') and n.endswith('.java')]
        for label,prefix in [('custody-baseline','sources/custody/baseline'),('custody-candidate','sources/custody/candidate-r2')]:
            run(label,[javac,'-source','8','-target','8','-encoding','UTF-8','-Xlint:-options','-sourcepath','','-classpath',str(parent)+':'+str(dep['custody_android']),'-d',a.out/(label+'-classes'),*source_group(prefix)])
        exports=[]
        for s in ('asm','asm.tree','asm.util','asm.commons'):exports+=['--add-exports','java.base/jdk.internal.org.objectweb.'+s+'=ALL-UNNAMED']
        tool=a.out/'custody-tool'
        run('custody-tool',[javac,*exports,'-d',tool,sources['sources/custody/source-r2/ApplyExplicitUnlaunched032.java']])
        custody=a.out/'custody-candidate.jar'
        run('custody-overlay',[java,*exports,'-cp',tool,'ApplyExplicitUnlaunched032',parent,a.out/'custody-baseline-classes',a.out/'custody-candidate-classes',custody,a.out/'CUSTODY-OVERLAY-PROOF.json'])
        for label,prefix in [('error-baseline','sources/errors/production/baseline'),('error-candidate','sources/errors/production/candidate')]:
            classes=a.out/(label+'-classes')
            run(label,[java,'-m','jdk.compiler/com.sun.tools.javac.Main','-source','8','-target','8','-encoding','UTF-8','-classpath',str(parent)+':'+str(dep['error_android']),'-sourcepath','','-d',classes,*source_group(prefix)])
            with zipfile.ZipFile(a.out/(label+'.jar'),'x',zipfile.ZIP_DEFLATED)as z:
                for p in sorted(classes.rglob('*.class')):z.write(p,str(p.relative_to(classes)))
        ee=['--add-exports=java.base/jdk.internal.org.objectweb.'+s+'=ALL-UNNAMED' for s in('asm','asm.tree','asm.util')]
        et=a.out/'error-tool';run('error-tool',[java,*ee,'-m','jdk.compiler/com.sun.tools.javac.Main',*ee,'-d',et,sources['sources/errors/production/source/ApplyReadOnlyErrorOverlay.java']])
        error=a.out/'error-merged-production.jar'
        run('error-overlay',[java,*ee,'-cp',et,'ApplyReadOnlyErrorOverlay',parent,a.out/'error-baseline.jar',a.out/'error-candidate.jar',error,a.out/'ERROR-OVERLAY-PROOF.json'])
        original=entries(parent);all_new={}
        expected=m['expected_class_pins']
        for candidate in (custody,error):
            values=entries(candidate)
            for name,raw in values.items():
                if name not in original or raw!=original[name]:
                    need(name not in all_new,'overlapping source overlays')
                    all_new[name]=raw
        need(set(all_new)==set(expected),'source rebuild class set differs')
        for name,raw in all_new.items():
            need(hashlib.sha256(raw).hexdigest()==expected[name],'rebuilt class not byte-identical: '+name)
        changed={n for n in all_new if n in original};added=set(all_new)-set(original)
        need(len(changed)==6 and len(added)==9 and len(original)-len(changed)==2824,'exact six/nine class delta')
        final=a.out/'hepta-readable-rebuilt032.jar'
        with zipfile.ZipFile(parent) as src,zipfile.ZipFile(final,'x')as dst:
            for info in src.infolist():dst.writestr(copy.copy(info),all_new.get(info.filename,original[info.filename]))
            for name in sorted(added):
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o644<<16
                dst.writestr(info,all_new[name])
        final_pin=pin(final)
        need(final_pin['bytes']==m['expected_complete_jar']['bytes'] and final_pin['sha256']==m['expected_complete_jar']['sha256'],'rebuilt complete production JAR differs')
        for r in m['sources']:check({'path':str(a.publication/r['relative_path']),'bytes':r['bytes'],'sha256':r['sha256']})
        for r in m['dependencies'].values():check(r)
        report.update(passed=True,compiled_jar=final_pin,qualified_entries_rebuilt=15,changed_original_entries=6,new_entries=9,unchanged_original_entries=2824,
            byte_exact_complete_production_jar=True,original_baseline_methods_compared=True,source_inputs_unchanged=True,
            tested_artifact_replaced=False,production_artifact_replaced=False,installed=False,signed=False,phone_qualified=False)
    except Exception as failure:report.update(error_type=type(failure).__name__,error=str(failure))
    report['commands']=commands
    dest=a.out/'RESULT.json';write(dest,encoded(report));print(json.dumps({'passed':report['passed'],'result':pin(dest),'compiled_jar':report.get('compiled_jar'),'error':report.get('error')}))
    return 0 if report['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
