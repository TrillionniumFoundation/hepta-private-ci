"""New immutable release installation; no lifecycle, credential or ledger writes."""
import argparse,ast,fcntl,hashlib,importlib.util,json,os,stat,sys
from pathlib import Path
CONFIG=Path('/home/qian-qi/.config/hepta-colab/release-map.json')
DISPATCH=Path('/home/qian-qi/.hepta-colab-releases/artifact-observation-dispatch-v336r1/release_dispatcher.py')
DISPATCH_SHA='17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264'
sha=lambda b:hashlib.sha256(b).hexdigest()
def need(v,c):
    if not v:raise ValueError(c)
def raw(p,cap=4<<20):
    p=Path(p);need(p.is_absolute() and all(not x.is_symlink() for x in (p,*p.parents)),'Canonical source')
    with p.open('rb') as f:
        a=os.fstat(f.fileno());body=f.read(cap+1);b=os.fstat(f.fileno())
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.geteuid()
        and a.st_size==len(body)<=cap and (a.st_mtime_ns,a.st_ctime_ns)==(b.st_mtime_ns,b.st_ctime_ns),
        'Stable bounded owned source')
    return body
def write(p,body):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    need(raw(p,max(len(body),1))==body,'Complete installed bytes')
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def stage(package,new,old,changed):
    root=Path(new['directory'])
    need(all(not q.is_symlink() for q in (root,*root.parents)),'New canonical release')
    root.mkdir(mode=0o700,exist_ok=False)
    for name,pin in new['files'].items():
        source=Path(old['directory'])/name
        if name in changed:source=package/name if name=='owned_gpu_cli.py' else package/'adapter_overlay'/name
        body=raw(source);need(sha(body)==pin,'Exact inherited or new source')
        ast.parse(body,filename=name);compile(body,name,'exec',dont_inherit=True);write(root/name,body)
    syncdir(root)

def main():
    p=argparse.ArgumentParser(allow_abbrev=False);p.add_argument('--package',required=True)
    p.add_argument('--approval',required=True);p.add_argument('--output',required=True)
    p.add_argument('--restore-original');a=p.parse_args()
    package=Path(a.package).resolve();approval=json.loads(raw(a.approval));plan=json.loads(raw(package/'INSTALL_PLAN.json'))
    output=Path(a.output);output.mkdir(mode=0o700,parents=False,exist_ok=False)
    need(approval['installation_authorized'] is True and approval['publication_verified'] is True
        and approval['install_plan_sha256']==sha(raw(package/'INSTALL_PLAN.json'))
        and approval['new_map_sha256']==plan['new_map_sha256'],'Concrete root-reviewed published new release')
    need(sha(raw(DISPATCH))==DISPATCH_SHA,'Unchanged normal dispatcher')
    with CONFIG.with_name('owned-gpu-release-install.lock').open('a+b') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        before=raw(CONFIG);write(output/'ROUTING_BEFORE.original.json',before)
        if a.restore_original:
            need(sha(before)==plan['new_map_sha256'],'Restore only this exact new manifest')
            desired=raw(a.restore_original)
            need(sha(desired)==plan['old_map_sha256'],'Restore exact original live bytes')
        else:
            need(sha(before)==plan['old_map_sha256'],'Live original routing unchanged')
            stage(package,plan['new_job_release'],plan['old_job_release'],plan['changed_files'])
            stage(package,plan['new_control'],plan['old_control'],plan['changed_files'])
            desired=raw(package/'NEW_RELEASE_MAP.json');need(sha(desired)==plan['new_map_sha256'],'Frozen new manifest')
            spec=importlib.util.spec_from_file_location('original_hepta_dispatch_validation',DISPATCH)
            module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
            module._routing_envelope(json.loads(desired))
            module._verify_release(plan['new_job_release']);module._verify_release(plan['new_control'])
        need(raw(CONFIG)==before,'Immediately before publication compare original bytes')
        temporary=CONFIG.with_name('owned-gpu-routing-publish.tmp')
        write(temporary,desired);os.replace(temporary,CONFIG);syncdir(CONFIG.parent)
        need(raw(CONFIG)==desired,'Whole published manifest readback')
        write(output/'ROUTING_AFTER.original.json',desired)
        write(output/'RESULT.json',(json.dumps({'passed':True,'restore':bool(a.restore_original),
            'before_sha256':sha(before),'after_sha256':sha(desired),'old_source_modified':False,
            'profiles_or_credentials_or_ledgers_modified':False,'runtime_allocated_or_rebound':False,
            'new_candidate_imported':False},sort_keys=True)+'\n').encode())
if __name__=='__main__':main()
