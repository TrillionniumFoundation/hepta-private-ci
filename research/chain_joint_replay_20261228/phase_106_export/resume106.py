"""Resume only the previously observed post-build disk stop. Never rewrites original files."""
from pathlib import Path
import runpy
import hashlib
import json
import os
import subprocess

ROOT=Path(__file__).resolve().parent
RUNNER=ROOT/'export106.py'
if hashlib.sha256(RUNNER.read_bytes()).hexdigest()!='3a8679465211393a16da2efa08aba8769b9b90caffc631ad759e42f01050183b':
    raise ValueError('frozen runner')
m=runpy.run_path(str(RUNNER))
for name in ('need','source','setup','pin','preflight','git','run','CARGO','ARGS','COMMIT','TREE','LOCK','FINAL','PIN','store','free'):
    globals()[name]=m[name]


def main(root):
    setup(root)
    orig=root.parent.parent/'step97/exchange'
    src=root/'src'
    prior=orig/'src878'
    need(not (root/'native').exists() and not (root/'export.stdout').exists() and
         not (root/'test-build.process.json').exists(),'first stop before exporter')
    prior_build=pin(root/'test-build.stdout')
    prior_stderr=pin(root/'test-build.stderr')
    need(prior_build['sha256']=='ff3f0faaab8e77a03fac4e74319b21e7e1ca96949a80b51b1644c50041615d32' and
         prior_stderr['sha256']=='74a77754a05a12d8cda5f4f53b8db8150f7c8c0a5b167bfdb04d992840db9b29','first build receipts')
    sp=json.loads((root/'sparse.json').read_bytes())
    need(sp["tree"]==TREE and sp["omitted"]==36222 and sp["before"]<54*2**30 and sp["after"]>54*2**30,'sparse transition')
    files=subprocess.check_output(['git','ls-files','-t','-z'],cwd=src).split(b'\0')
    omitted=[s[2:] for s in files if s.startswith(b'S ')]
    need(len(omitted)==sp["omitted"] and all(p.startswith(b'evidence/') for p in omitted)
         and hashlib.sha256(b'\0'.join(omitted)).hexdigest()==sp['omitted_list_sha256'],'archive entries')
    need(git(src,'write-tree')==TREE,'sparse tree')
    before=source(src)
    need(before==source(prior) and pin(orig/"build/debug/trnm-pon-node")["sha256"]==PIN,'independent source')
    first=preflight(root,src,"-resume")
    print('preflight',first['result'],first['free'],flush=True)
    tools={name:subprocess.check_output([name,"version" if name=="openssl" else "--version"],cwd=src).decode().strip()
           for name in ("cargo","rustc","openssl")}
    build=run(root,src,"test-recheck",CARGO+["--no-run","--message-format=json-render-diagnostics"])
    listing=[json.loads(s) for s in (root/"test-recheck.stdout").read_bytes().splitlines()]
    tests=[p for p in listing if p.get("reason")=="compiler-artifact" and p["target"]["name"]=="pq_application_local_cli"]
    need(len(tests)==1 and listing[-1]=={"reason":"build-finished","success":True},"test binary")
    exe=Path(tests[0]["executable"])
    need(exe.parent==root/"target/debug/deps" and "pq-native-openssl" in tests[0]["features"],"pinned target")
    binary=pin(exe)
    need(not (root/"native").exists() and before==source(src),"pre-export")
    actual=run(root,src,"export",CARGO+ARGS)
    need(pin(exe)==binary and before==source(src)==source(prior) and
         pin(orig/"build/debug/trnm-pon-node")["sha256"]==PIN,"unchanged sources and original CLI")
    final=preflight(root,src,"-after")
    input_files={}
    for name in ["application.json","manifest.json"]+[n+"/packet.bin" for n in FINAL]+[n+"/receiver/native.sqlite" for n in FINAL]:
        input_files[name]=pin(root/"native"/name)
    manifest=json.loads((root/"native/manifest.json").read_bytes())
    need(manifest["chain_source"]==COMMIT and manifest["public_test_material"] is True and
         manifest["production_activation"] is False and manifest["target_admitted"] is False,"manifest posture")
    need((root/"native/manifest.json").read_bytes() in (root/"export.stdout").read_bytes(),"manifest stdout")
    info=dict(source=COMMIT,tree=TREE,lock=LOCK,source_files=before,tools=tools,packages=162,
              preflight_before=first,preflight_after=final,runner=pin(RUNNER),resume=pin(root/'resume106.py'),
              interrupted=dict(stdout=prior_build,stderr=prior_stderr,original_preflight=pin(root/'pf-before.json'),
                    sparse=sp,outer_exit=1,reason='post-build disk floor',target_started=False),
              build=build,test_binary=binary,features=tests[0]["features"],test_target=exe.name,export=actual,
              materials=input_files,old_cli=PIN,original_unchanged=True,empty_before=True,production=False)
    store(root/"export.json",info)
    print("exported",pin(root/"export.json"),input_files["manifest.json"],flush=True)


if __name__=='__main__':
    main(ROOT)
