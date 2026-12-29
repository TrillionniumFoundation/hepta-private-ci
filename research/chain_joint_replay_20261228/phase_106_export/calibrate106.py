"""Native packet parity and calibration using the real 878b8f9b development CLI."""
from pathlib import Path
import hashlib,json,os,runpy,shutil,subprocess

HOME=Path(__file__).resolve().parent
if hashlib.sha256((HOME/'export106.py').read_bytes()).hexdigest()!='3a8679465211393a16da2efa08aba8769b9b90caffc631ad759e42f01050183b':
    raise ValueError("frozen runner")
tools=runpy.run_path(str(HOME/'export106.py'))
for name in ('digest','need','setup','pin','save','store','free','source','preflight','PIN','COMMIT','TREE','LOCK','FINAL'):
    globals()[name]=tools[name]
PREV=HOME.parent.parent/'step97/exchange'
NATIVE=HOME/'native'
META='d34bacf0877fe7e71ada2941e6cd953752201c0510343181254dd1e725c7a87d'
SOURCE='8da5b8c1916001574bc53841853916166e5eb78cfdb303ee4c32903bf4a61333'
PREV_META='9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be'
CLI=PREV/'build/debug/trnm-pon-node'


def fixed():
    need(pin(HOME/'export.json')['sha256']==META and pin(PREV/'built.json')['sha256']==PREV_META and
         pin(CLI)['sha256']==PIN and pin(HOME/'prefix106.rs')['sha256']==SOURCE,'fixed inputs')
    meta=json.loads((HOME/'export.json').read_bytes())
    prior=json.loads((PREV/'built.json').read_bytes())
    need(prior['source']==meta['source']==COMMIT and prior['tree']==meta['tree']==TREE and
         prior['lock']['sha256']==meta['lock']==LOCK and prior['features']==meta['features'],'same source')
    for path,spec in meta['materials'].items():
        need(pin(NATIVE/path)==spec,'native export changed')
    need(source(HOME/'src')==meta['source_files'],'source after')
    return meta,prior


def rust(name,libs):
    free(HOME)
    deps=PREV/'build/debug/deps'
    args=['rustc','--edition=2021','-C','debuginfo=0','-L','dependency='+str(deps)]
    for f,info in sorted(libs.items()):
        got=pin(deps/f)
        need(got=={'bytes':info['size'],'sha256':info['sha256']},'published library')
        args+=['--extern',f.split('-')[0].removeprefix('lib')+'='+str(deps/f)]
    need(not (HOME/name).exists(),'independent helper')
    args += [str(HOME/(name+'.rs')),'-o',str(HOME/name)]
    r=subprocess.run(args,cwd=HOME/'src',capture_output=True,timeout=120)
    save(HOME/(name+'.stderr'),r.stderr)
    print('build',name,r.returncode,free(HOME),flush=True)
    need(r.returncode==0,'helper build')
    return pin(HOME/name)


def delta(a,b):
    x,y=a.read_bytes(),b.read_bytes()
    pos=[i for i,(l,r) in enumerate(zip(x,y)) if l!=r]
    return dict(prior=pin(a),actual=pin(b),compared=min(len(x),len(y)),different=len(pos),length_delta=len(y)-len(x),
                first_changed=pos[0] if pos else None,last_changed=pos[-1] if pos else None)


def main():
    setup(HOME)
    meta,prev=fixed()
    need(free(HOME)>54*2**30+110*2**20,'margin')
    pf=preflight(HOME,HOME/'src','-helper')
    scratch=HOME/'baseline'
    scratch.mkdir(mode=0o700)
    for file in ('manifest.json','application.json'):
        save(scratch/file,(NATIVE/file).read_bytes())
    for k in FINAL:
        save(scratch/(k+'.bin'),(NATIVE/k/'packet.bin').read_bytes())
    manifest=json.loads((scratch/'manifest.json').read_bytes())
    conf=manifest['configuration_sha256']
    save(HOME/'manifest.sha256',meta['materials']['manifest.json']['sha256'].encode())
    shutil.copytree(NATIVE/'task/receiver',scratch/'source')
    need(pin(scratch/'source/native.sqlite')==meta['materials']['task/receiver/native.sqlite'],'H1 witness clone')
    binary=rust('prefix106',prev['libraries'])
    proc=subprocess.run([str(HOME/'prefix106')],cwd=scratch,capture_output=True,timeout=60)
    save(scratch/'prefix-result.json',proc.stdout)
    save(scratch/'prefix-result.stderr',proc.stderr)
    need(proc.returncode==0,'decoder')
    info=json.loads(proc.stdout)
    need(info['prefix_exact'] and info['source_height']==1 and info['receiver_height']==info['admissions_by_helper']==0,
         'empty receiver')
    need(pin(scratch/'prefix.bin')['sha256']==info['prefix_sha256'] and info['prefix_bytes']==53571,'prefix')
    print('codec',len(info['checks']),info['prefix_bytes'],info['prefix_sha256'],flush=True)
    entries=[]
    cases=[('init-0','prefix'),('init-1','prefix'),('init-2','prefix'),('init-3','task')]+[
           ('task-'+str(i),'task') for i in range(7)]+[('after-prefix','prefix'),('after-task','task')]
    for label,kind in cases:
        payload=(scratch/(kind+'.bin')).read_bytes()
        action='submit' if label in ('init-1','task-1') else 'packet-status'
        need(pin(CLI)['sha256']==PIN and pin(scratch/'application.json')['sha256']==conf,'node')
        cmd=[str(CLI),action,'--development','--store',str(scratch/'receiver'),'--workers','1','--packet-stdin',
             '--pq-application-config',str(scratch/'application.json'),'--pq-application-config-sha256',conf]
        proc=subprocess.run(cmd,input=payload,cwd=scratch,capture_output=True,timeout=15,
                   env={"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","TMPDIR":str(scratch)})
        save(scratch/(label+'.json'),proc.stdout)
        need(proc.returncode==0,'node '+label)
        d=json.loads(proc.stdout)
        need(d['local_owner_only'] is True and d['production_activation'] is False and
             d['pq_application_context']['packet_sha256']==digest(payload),'local test')
        entries.append(dict(name=label,input=digest(payload),cli=PIN,output=pin(scratch/(label+'.json')),exit=0,action=action))
    need(entries[3]['output']==entries[4]['output'] and all(entries[i]['output']==entries[-1]['output']
        for i in range(6,11)),'cold reads')
    before=PREV/'fixture'
    changes={}
    for key,actual in [('manifest.json','manifest.json'),('application.json','application.json'),
                       ('task/packet.bin','task.bin'),('prefix.bin','prefix.bin')]:
        changes[key]=delta(before/key,scratch/actual)
    old=json.loads((before/'manifest.json').read_bytes())
    fields=[k for k in manifest if old[k]!=manifest[k]]
    post=preflight(HOME,HOME/'src','-decode-after')
    need(fixed()==(meta,prev),'inputs after')
    receipt=dict(changed=changes,changed_manifest_keys=fields,preflight=pf,after=post,program=pin(HOME/'calibrate106.py'),
                 helper=binary,helper_source=pin(HOME/'prefix106.rs'),helper_output=pin(scratch/'prefix-result.json'),
                 helper_exit=0,profile='local development',calibration=entries,hepta_caller=False,activation=False)
    store(HOME/'baseline.json',receipt)
    print('bound',pin(HOME/'baseline.json'),fields,'remaining',free(HOME))


if __name__=='__main__':
    main()
