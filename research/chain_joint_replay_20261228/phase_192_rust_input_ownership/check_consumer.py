"""Reconcile source-only tests, selected primary/supplementary products and a separate metadata compiler receipt."""
from pathlib import Path
import sys,re,hashlib,base64,zlib,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,sha,data,need,path_ok
from verify import digest,analyze,LABELS
KIT=['codex_hepta_'+v for v in ['learning_artifacts','learning_ledger']]
MAIN=['codex_'+label.split(':')[-1].replace('-','_')for label in LABELS]
PUBLIC=['trnm_'+v for v in ['crypto_primitives','protocol','release_bundle']]
ARGS=['--crate-type=lib','--crate-name=joint_api_check','--edition=2024','--target=x86_64-unknown-linux-gnu',
          '--emit=metadata=api.rmeta,dep-info=api.d','-Dwarnings','--error-format=json','consumer.rs']
def source(version):
    lines=data('formatter-job')
    need(lines['state']=='succeeded'and lines['exit']==0 and lines['host']=='rog','formatter receipt')
    reports=lines['output'].strip().splitlines()
    need([k+' '+sha(read(k))for k in ('declare.py','project.py','consume.py')]==reports[:3],'three deployed programs')
    files=['shared.rs']+(['portfolio.rs']if version=='883'else[])
    body=b'\n'.join(read(k)for k in files)
    digest=sha(body)
    need('RUSTFMT '+version+' 0 '+digest+' '+digest in reports,'combined source')
    text=body.decode()
    externs=re.findall('(?m)^pub extern crate ([a-z_0-9]+)',text)
    need(sorted(externs)==sorted(MAIN+PUBLIC+KIT),'external imports')
    methods=re.findall('(?m)^pub const ([A-Z_]+):',text)
    names=['READ','RECHECK']
    if version=='883':names+=['NEW','SNAPSHOT','BINDING','OUTPUTS','DECIDE','CONFIRM_REFINEMENT','CONFIRM_EMISSION','WORLD_DIGEST','TARGET_DIGEST']
    need(methods==names and 'fn main(' not in text and '#![forbid(unsafe_code)]'in text,'method signatures')
    return dict(sources={k:sha(read(k))for k in files},digest=digest,methods=methods,imports=externs)
def job(v,trial):
    name='consume-'+v+'-'+trial
    packet=data(name+'-job');record=data(name)
    need(packet['state']=='succeeded'and packet['exit']==0 and packet['host']=='rog','native compiler receipt')
    key,h,b64=packet['output'].split()
    need(key=='CONSUMER'and h==sha(read(name+'.json'))and zlib.decompress(base64.b64decode(b64,validate=True))==read(name+'.json'),'compiler record')
    return record
def verify(v,trial='01'):
    src=source(v);obs=job(v,trial)
    need(obs['trial']==trial and obs['version']==v and obs['sources']==src['sources']and obs['body']==src['digest'],'same source')
    need(obs['script']==sha(read('consume.py'))and obs['args']==ARGS and obs['nice']>=12,'same settings')
    need(obs['version_line'].startswith('rustc 1.96.0 ') and 'host: x86_64-unknown-linux-gnu'in obs['version_line'],'matching Rust native compiler')
    need(obs['sysroot']+'/bin/rustc'==obs['compiler']and path_ok(obs['compiler'])and digest(obs['tool']['sha256'])and obs['tool']['bytes']>0,'same binary location')
    first=data('query'+v+'-actions');second=data('projection-'+v);prior=data('supplement-'+v)
    need(obs['terminal']==sha(read('build'+v+'-terminal.json'))and obs['primary']==sha(read('query-result-'+v+'.json'))and obs['supplement']==sha(read('supplement-'+v+'.json')),'existing successful analyses')
    need(prior['end']<=obs['began']<=obs['compiler_start']<=obs['compiler_end']<=obs['checked']and obs['elapsed_ns']>0,'ordered compiler interval')
    need(obs['same_after']and obs['code']==0 and obs['extra_output_count']==0 and obs['diagnostics']==[],'terminal type check')
    need(obs['directories']>=obs['materialized_directories']>0 and all(digest(obs[k])for k in ['search_digest','argv_digest']),'search paths')
    need(all(obs[k]==dict(bytes=0,sha256=sha(b''))for k in ['stdout','stderr']),'warning-free')
    need(set(obs['products'])=={'api.rmeta','api.d'} and all(item['bytes']>0 and digest(item['sha256'])for item in obs['products'].values()),'metadata plus dep-info')
    need(not any(obs[k]for k in ['linking','runtime_execution','production_activation']),'scope')
    libs=obs['archives']
    need(set(libs)==set(src['imports']),'complete archive coverage')
    primary={row['crate'][0]:row for row in first['selected']}
    ownership={}
    for lib,record in libs.items():
        relative=record['raw'];saved=record['archive'];size=record['bytes'];h=record['sha256']
        need(path_ok(relative)and path_ok(saved)and Path(relative).name==Path(saved).name and digest(h)and size>0,'protected archive binding')
        need(re.fullmatch('lib'+lib+'-[0-9]+[.]rlib',Path(relative).name),'expected file name')
        scope=[]
        if lib in primary:
            p=primary[lib]
            need('bazel-out/local_linux-fastbuild/bin/'+p['output']==relative and p['materialized']=={'bytes':size,'sha256':h},'corresponding original output')
            group='saved-build'if lib in MAIN else'public-build'
            need(saved=='strict'+v+'/'+group+v+'/'+Path(relative).name,'primary archive location')
            scope.append('primary')
        if lib in MAIN:
            item=second['libraries'][LABELS[MAIN.index(lib)]]
            need(item['archive']==relative and item['size']==size and item['digest']==h,'seven-target projection')
            if lib not in primary:need(saved=='strict883/linked-'+v+'/'+Path(relative).name,'linked archive location')
            scope.append('seven_target')
        if lib in KIT:
            need(relative.startswith('bazel-out/local_linux-fastbuild/bin/codex-rs/'+lib.removeprefix('codex_').replace('_','-')+'/'),'Agentd retained direct dependency')
            need(saved=='research-pass/check-'+v+'-'+trial+'/'+Path(relative).name,'preserved own copy')
            scope.append('agentd_auxiliary_extern')
        need(scope,'origin')
        ownership[lib]=scope
    return dict(version=v,trial=trial,methods=src['methods'],compiler=obs['tool'],direct_archives=len(libs),
        direct_archive_bytes=sum(t['bytes']for t in libs.values()),directories=obs['directories'],materialized_directories=obs['materialized_directories'],
        scope=ownership,metadata=obs['products']['api.rmeta'],start=obs['compiler_start'],end=obs['compiler_end'],elapsed_ns=obs['elapsed_ns'],
        exit=obs['code'],runtime_execution=False,production_activation=False)
def report(mode):
    scope=analyze(mode)
    out={'source':{v:source(v)for v in ('562','883')},'delta':scope['source_delta'],'production_activation':False}
    if mode!='source':out['prior']=verify('562')
    if mode=='both':out['joined']=verify('883')
    return out
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['source','prior','both'],default='both')
    print(json.dumps(report(p.parse_args().mode),sort_keys=True,indent=1))
