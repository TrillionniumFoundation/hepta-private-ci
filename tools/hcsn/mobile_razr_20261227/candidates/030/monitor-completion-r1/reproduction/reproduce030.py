#!/usr/bin/env python3
"""Replay exact030 sources in a new HOST directory; preserve all original history."""
import argparse,hashlib,json,shutil,subprocess,sys
from pathlib import Path

def need(ok,why):
    if not ok:raise RuntimeError(why)

def pin(path):
    p=Path(path);h=hashlib.sha256();n=0
    with p.open('rb') as f:
        while b:=f.read(1024*1024):n+=len(b);h.update(b)
    return {'path':str(p),'bytes':n,'sha256':h.hexdigest()}

def matches(path,row):
    got=pin(path);need(got['bytes']==row['bytes'] and got['sha256']==row['sha256'],'pinned input differs: '+str(path));return got

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--source-root',type=Path,required=True)
    a.add_argument('--manifest-sha256',required=True)
    a.add_argument('--out',type=Path,required=True)
    args=a.parse_args()
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
    source=args.source_root.resolve(strict=True);manifest=source/'PUBLICATION-MANIFEST.json'
    raw=manifest.read_bytes();need(hashlib.sha256(raw).hexdigest()==args.manifest_sha256,'reviewed source manifest required')
    m=json.loads(raw);need(m['schema']=='hepta.030.complete-production-reproduction-publication.v1','wrong publication schema')
    need(not args.out.exists() and args.out.is_absolute() and args.out.parent.resolve()==args.out.parent,
         'new absolute replay directory required')
    def inputs():
        for row in m['files']:
            rel=Path(row['relative_path']);need(not rel.is_absolute() and '..' not in rel.parts,'unsafe source path')
            p=source/rel;need(p.resolve(strict=True)==p and p.is_file(),'regular source required');matches(p,row)
        external=json.loads((source/'reproduction/EXTERNAL-INPUTS.json').read_bytes())
        for row in external['files']:matches(row['path'],row)
        return len(external['files'])
    external_count=inputs();args.out.mkdir(mode=0o700);out=args.out
    report={'schema':'hepta.030.complete-source-reproduction-result.v1','passed':False,'phone_operations':0,
      'apk_operations':0,'production_sources_recompiled':True,'original_history_modified':False,
      'original_inline_compile_script_available':False,'recorded_compile_argv_replayed':True,
      'manifest':pin(manifest),'external_input_count':external_count,'commands':[]}
    def run(label,argv,expected_exit):
        c=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=220)
        stdout=out/(label+'.stdout');stderr=out/(label+'.stderr');stdout.write_bytes(c.stdout);stderr.write_bytes(c.stderr)
        report['commands'].append({'label':label,'argv':argv,'returncode':c.returncode,'stdout':pin(stdout),'stderr':pin(stderr)})
        need(c.returncode==expected_exit,'unexpected exit '+label+': '+c.stderr.decode(errors='replace')[-1200:])
    try:
        for row in m['files']:
            rel=Path(row['relative_path'])
            if rel.parts[0]!='production':continue
            dest=out/Path(*rel.parts[1:]);dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source/rel,dest);matches(dest,row)
        run('frontend',['/usr/bin/python3','-I','-B',str(source/'reproduction/compile_frontend030.py'),
             '--root',str(out),'--recorded-receipt',str(source/'evidence/compile-r1/RESULT.json'),
             '--expected-class-pins',str(source/'reproduction/COMPILED-CLASS-PINS.json')],0)
        run('historical-overlay',['/usr/bin/python3','-I','-B',str(out/'source-r3/build_overlay.py')],1)
        h=json.loads((out/'overlay-r3/RESULT.json').read_bytes())
        expected=json.loads((source/'reproduction/COMPILED-CLASS-PINS.json').read_bytes())['historical_result']
        need(h['passed'] is False and 'PROFILE_SCOPE_MISMATCH' in h['error']
             and [{'name':r['name'],'returncode':r['returncode']} for r in h['commands']]==expected['commands'],
             'historical protocol-7 fixture failure must remain explicit')
        original_proof=json.loads((source/'evidence/overlay-r3/OVERLAY-PROOF.json').read_bytes())
        new_proof=json.loads((out/'overlay-r3/OVERLAY-PROOF.json').read_bytes())
        need(new_proof==original_proof,'exact method overlay proof changed')
        for name,key in [('hepta-actual029-monitor-completion-candidate.jar','candidate'),
                         ('hepta030-monitor-completion-four-classes.jar','donor')]:
            matches(out/'overlay-r3'/name,original_proof[key])
        run('final-r4-regression',['/usr/bin/python3','-I','-B',str(out/'tests-r4/qualify.py')],0)
        final=json.loads((out/'test-r4/RESULT.json').read_bytes())
        recorded=json.loads((source/'evidence/test-r4/RESULT.json').read_bytes())
        need(final['passed'] is True and final['baseline']==recorded['baseline'] and final['fixed']==recorded['fixed'],
             'final protocol-4 actual regression differs')
        need(inputs()==external_count,'original inputs changed')
        report.update(passed=True,frontend_result=pin(out/'compile-r1/RESULT.json'),
          historical_overlay_result=pin(out/'overlay-r3/RESULT.json'),final_regression=pin(out/'test-r4/RESULT.json'),
          baseline=final['baseline'],fixed=final['fixed'],exact_production_jar_and_donor_reproduced=True,
          original_sources_and_toolchain_preserved=True)
    except Exception as e:report.update(error_type=type(e).__name__,error=str(e))
    result=out/'REPRODUCTION-RESULT.json';result.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':report['passed'],'result':pin(result),'error':report.get('error'),'phone_operations':0}))
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
