"""Verify the recovered test patch and replay the shallow promisor failure without external traffic."""
from pathlib import Path
import json,sys,subprocess,tempfile,os,hashlib,re
from ..main_delta11_20261229.check import check,blob
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
from ..main_delta20_20261229.check import DOC as D20
from ..main_delta22_20261229.check import HEAD as BASE
HEAD="1c2fa56e44d588436b9b71fa79de72b850055583"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta23_20261229"
ID=52496722335
A="research/cell_system_review_20261229"
REL=A+"/ci_input_v2/followup_run_"+str(ID)
Q="tools/hcsn/qualification_20261229"
TEST=Q+"/renewal_inputs_tests.py"
FLOW=".github/workflows/hcsn-numerics.yml"
TRAP="unrelated/absent.txt"

def replay(root,prior,folder,old):
    source=folder/"full"
    dest=folder/"sparse"
    source.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','PYTHON'))}
    env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file',
               GIT_TERMINAL_PROMPT='0',LC_ALL='C',PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(folder))
    def git(cwd,*args,verify=True):
        p=subprocess.run(['git',*args],cwd=cwd,capture_output=True,text=True,timeout=60,env=env)
        if verify:check(p.returncode==0,p.stderr[-300:])
        return p
    pins=read(D20/"CI_TREE.json")
    for r in pins:
        name=r['filename']
        data=blob(prior,name,r['sha'])
        if not old and name==TEST:data=(root/name).read_bytes()
        f=source/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(data)
    for name,data in [(FLOW,(prior/FLOW).read_bytes()),(TRAP,b"fixture not included in the sparse checkout\n")]:
        f=source/name
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(data)
    check(identity(source/TEST)==identity(root/(REL+"/SOURCE_BEFORE.txt" if old else TEST)),'identity')
    lines=(source/FLOW).read_text().split('sparse-checkout: |')[1].splitlines()[1:]
    dirs=[]
    for line in lines:
        if not line.startswith("            "):break
        dirs.append(line.strip())
    check(len(dirs)==15 and TRAP.split('/')[0] not in dirs and len(pins)==238,"workflow")
    git(source,"init","-q","-b","trial")
    git(source,"config","uploadpack.allowFilter","true")
    git(source,"add","--force",".")
    git(source,"-c","user.name=Local","-c","user.email=local@example.invalid",
        "commit","-q","-m","temporary fixture")
    git(folder,"clone","-q","--depth=1","--no-checkout","--filter=blob:none",
        "--upload-pack=git -c uploadpack.allowFilter=true upload-pack",source.as_uri(),str(dest))
    git(dest,"sparse-checkout","set","--cone",*dirs)
    git(dest,"checkout","-q")
    check(git(dest,"rev-parse","--is-shallow-repository").stdout.strip()=="true" and
          git(dest,"config","remote.origin.promisor").stdout.strip()=="true","partial")
    oid=git(source,"rev-parse","HEAD:"+TRAP).stdout.strip()
    def missing():
        return "?"+oid in git(dest,"rev-list","--objects","--all","--missing=print").stdout.splitlines()
    check(missing() and not (dest/TRAP).exists(),"not actually missing")
    def run(cwd):
        p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",Q,"-p","*_tests.py","-v"],
                         cwd=cwd,env=env,capture_output=True,text=True,timeout=120)

        lines=p.stderr.splitlines()
        tests={s.split(" ")[0]:s.split(" ... ")[-1] for s in lines if s.startswith('test_') and ' ... ' in s}
        check(len(tests)==8 and "Ran 8 tests" in p.stderr,"discovery")
        return dict(exit=p.returncode,tests=tests,
                    clone128="clone" in p.stderr and "exit status 128" in p.stderr)
    full=run(source)
    partial=run(dest)
    check(full["exit"]==0 and set(full["tests"].values())=={"ok"},"full")
    check(missing(),"hidden fetch")
    control=git(folder,"clone","--shared","--no-checkout","--quiet",str(dest),str(folder/"control"),verify=False)
    check(missing(),"control fetched missing blob")
    if old and partial["exit"]:
        check(list(partial["tests"].values()).count("ok")==7 and partial["clone128"] and
            partial["tests"]["test_actual_git_sparse_layout_and_old_omission"]=="ERROR",str(partial))
    else:check(not partial["exit"] and set(partial["tests"].values())=={"ok"},"sparse")
    return dict(git=git(source,"--version").stdout.strip(),files=len(pins),
           tree=git(source,"rev-parse","HEAD^{tree}").stdout.strip(),
           workflow=identity(source/FLOW),tested=identity(source/TEST),
           full=full,partial=partial,unfetched=True,control_exit=control.returncode,
           lazy_disabled="lazy fetching disabled" in control.stderr,
           promisor="promisor" in control.stderr)

def run(root,prior):
    n=inventory(root,read(DOC/"SOURCES.json"),BASE,HEAD,3,16)
    f=root/REL
    m=read(f/"EVIDENCE_MANIFEST.json")
    check(m['failed_run']==ID and len(m['files'])==14 and not m['original_local_source_freeze_recovered'],'scope')
    for v in m['files']:
        b=blob(root,v['path'],v['git_blob'])
        check(len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256'],v['path'])
    run=read(f/'RUN.json')
    check(run['id']==ID and run['head_sha']==m['failed_head'] and run['conclusion']=='failure' and
          read(f/'ARTIFACTS.json')['total_count']==0,'ci')
    before=(f/'SOURCE_BEFORE.txt').read_bytes()
    check((prior/TEST).read_bytes()==before,"before")
    obs=read(root/A/"validation/IMAGE_CI_MEMORY_FORMAT_OBSERVATION.json")
    check(obs['exit_code']==0 and obs['rust_set_before_sha256']==obs['rust_set_after_sha256']
          and obs['rust_paths_before']==obs['rust_paths_after']==6660 and not obs['changed_paths'],'format report')
    out={}
    with tempfile.TemporaryDirectory() as scratch:
        p=Path(scratch)
        (p/TEST).parent.mkdir(parents=True)
        (p/TEST).write_bytes(before)
        subprocess.run(['git','apply','--whitespace=error-all',str(f/'SOURCE.patch')],cwd=p,check=True)
        check((p/TEST).read_bytes()==(root/TEST).read_bytes(),"patch")
    for old in [True,False]:
        with tempfile.TemporaryDirectory() as scratch:
            out["old" if old else "current"]=replay(root,prior,Path(scratch),old)
    return dict(commit=HEAD,changes=16,bytes=n,restored_files=14,original_ci_pass=False,
           replay=out,scientific_reruns=0)

if __name__=="__main__":
    print(json.dumps(run(*[Path(k).resolve() for k in sys.argv[1:]]),indent=2))
