"""Derive script constants from an independent native calibration. No historical file edits."""
from pathlib import Path
import json,runpy,subprocess,sys

ROOT=Path(__file__).resolve().parent
lib=runpy.run_path(str(ROOT/'calibrate106.py'))
for key in ('need','digest','setup','pin','save','store','free','preflight','fixed','rust','COMMIT','CLI','PIN','PREV','NATIVE'):
    globals()[key]=lib[key]

OLD={
    'open97.rs':'27bfdb060dda1cb08fd591d61fabcb4936066e5abf42b17e6c5f7cb1dded6bb8',
    'verify97.py':'8d9ed39fd1ed3726038f130545f1d70e4aee1fe86a2aa0aca37ca48a7b1ae884',
    'relay97.py':'6a4e0208641d38659edccba2962e262a6b6662b6009e1e5762bc699b0f76589c',
    'prime14.py':'8086c388a45878a23a9b1c799fc9c67622fd0240f8b66086a319a357a1eaa83d',
    'exchange97.py':'97d2302727a39e7aa0ff59221bc37a32d06ff5f5ad4b88353233ab93c2bc6dbf',
    'built.json':'9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be',
}


def transforms(old,root,baseline,binding):
    values={}
    for mapping in binding['updates'].values():
        values.update(mapping)
    values[baseline['changed']['prefix.bin']['prior']['sha256']]=baseline['changed']['prefix.bin']['actual']['sha256']
    ref=json.loads((root/'baseline/prefix-result.json').read_bytes())
    values['55e1f64086744d99f84ef09df32636dec70331639d81d05d31662d0ee0677631']=ref['prefix_block']
    for item in baseline['calibration']:
        name=item['name']
        side='prime' if name.startswith('init-') else 'normal'
        original=(old/'runs/cli_only_97'/side/(name+'.json')).read_bytes()
        m=item['output']
        need(len(original)==m['bytes'] and item['exit']==0 and item['cli']==PIN
             and m==pin(root/'baseline'/(name+'.json')),'calibration bytes')
        need(values.setdefault(digest(original),m['sha256'])==m['sha256'],'unambiguous mapping')
    return values


def swap(data,values):
    for old,new in values.items():
        data=data.replace(old.encode(),new.encode())
    return data


def verify_sources(old):
    for file,sha in OLD.items():
        need(pin(old/file)['sha256']==sha,'fixed prior adapter')


def as_build(info):
    return dict(sha256=info['sha256'],size=info['bytes'])


def main():
    setup(ROOT)
    meta,old=fixed()
    verify_sources(PREV)
    binder=runpy.run_path(str(ROOT/'bind106.py'))
    bound=json.loads((ROOT/'binding.json').read_bytes())
    need(all(bound[k]==v for k,v in binder['generate'](ROOT).items()),'public constants')
    baseline=json.loads((ROOT/'baseline.json').read_bytes())
    mapping=transforms(PREV,ROOT,baseline,bound)
    pf=preflight(ROOT,ROOT/'src','-adapter')
    # Generate a new empty-receiver helper, never point ordinary tests at a pre-admitted owner.
    save(ROOT/'open106.rs',swap((PREV/'open97.rs').read_bytes(),mapping))
    helper=rust('open106',old['libraries'])
    newcli=ROOT/'build/debug/trnm-pon-node'
    newcli.parent.mkdir(parents=True)
    save(newcli,CLI.read_bytes())
    newcli.chmod(0o700)
    need(pin(newcli)==pin(CLI),'node byte identity')
    for name in ('prefix.bin','application.json','manifest.json','task/packet.bin'):
        original=ROOT/'baseline/prefix.bin' if name=='prefix.bin' else NATIVE/name
        dest=ROOT/'fixture'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        need(pin(original)==baseline['changed'][name]['actual'],'input identity')
        save(dest,original.read_bytes())
    built=dict(source=COMMIT,tree=meta['tree'],cli=as_build(pin(newcli)),helper=as_build(helper),fixture_source=COMMIT,
               helper_source=as_build(pin(ROOT/'open106.rs')),libraries=old['libraries'],lock=old['lock'],
               cargo=meta['tools']['cargo'],rustc=meta['tools']['rustc'],features=meta['features'],
               manifest=as_build(pin(ROOT/'fixture/manifest.json')),production=False)
    store(ROOT/'built.json',built)
    need((ROOT/'built.json').stat().st_size==1606,'build schema')
    mapping.update({old['helper']['sha256']:helper['sha256'], OLD['built.json']:pin(ROOT/'built.json')['sha256']})
    save(ROOT/'prime14.py',(PREV/'prime14.py').read_bytes())
    relay=swap((PREV/'relay97.py').read_bytes(),mapping).replace(b'pinned 660e56d public inputs',b'pinned 878b8f9b public inputs')
    save(ROOT/'relay106.py',relay)
    mapping.update({OLD['relay97.py']:digest(relay),'relay97.py':'relay106.py','open97':'open106'})
    for name in ('exchange','verify'):
        dest=ROOT/(name+'106.py')
        save(dest,swap((PREV/(name+'97.py')).read_bytes(),mapping))
        print(dest.name,pin(dest),flush=True)
    module=runpy.run_path(str(ROOT/'exchange106.py'))
    module['calibrate']('cli_only_106')
    check=ROOT/'runs/cli_only_106'
    for item in baseline['calibration']:
        f=item['name']+'.json'
        side='prime' if f.startswith('init-') else 'normal'
        need((check/side/f).read_bytes()==(ROOT/'baseline'/f).read_bytes(),'all thirteen outputs identical')
    r=subprocess.run([sys.executable,'-IBO',str(ROOT/'verify106.py'),str(check)],cwd=ROOT,capture_output=True,timeout=20)
    save(ROOT/'verify106.stderr',r.stderr)
    need(r.returncode==0,'calibration verification')
    save(ROOT/'calibrated106.json',r.stdout)
    need(fixed()==(meta,old),'initial inputs unchanged')
    report=dict(before=pf,after=preflight(ROOT,ROOT/'src','-adapter-after'),exit=r.returncode,
                adapter=pin(ROOT/'adapt106.py'),prior=OLD,
                files={f:pin(ROOT/f) for f in ['open106.rs','prime14.py','relay106.py','exchange106.py',
                     'verify106.py','built.json','calibrated106.json']},cli_outputs_equal=13,
                linked=False,production=False)
    store(ROOT/'adapted.json',report)
    print('ok',pin(ROOT/'calibrated106.json'),free(ROOT),flush=True)


if __name__=='__main__':
    main()
