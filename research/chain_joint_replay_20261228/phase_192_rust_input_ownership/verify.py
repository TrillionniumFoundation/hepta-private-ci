"""Bind the supplemental analysis, selected outputs and all nine incoming Rust paths."""
from pathlib import Path
import sys,json,re,hashlib,base64,zlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from check_module import inspect,AG,OP,ND
from trees import need,sha,data,read,PRIVATE,JOINT
MAIN=['hepta-fleet','hepta-neuron','hepta-agentd','hepta-infer-worker-host']
EXTRA=['hepta-bellman-operator','hepta-ndu','hepta-types']
LABELS=['//codex-rs/'+k+':'+k for k in MAIN+EXTRA]
def digest(s):return type(s)is str and re.fullmatch('[0-9a-f]{64}',s)
def envelope(version):
    job=data('query-job-'+version)
    need(job['host']=='rog'and job['state']=='succeeded'and job['exit']==0,'supplementary job')
    lines=job['output'].strip().splitlines()
    need(len(lines)==2,'two collector results')
    for line,key in zip(lines,['SUPPLEMENT','PROJECTION'],strict=True):
        tag,h,s=line.split();file=key.lower()+'-'+version+'.json'
        need(tag==key and sha(read(file))==h and zlib.decompress(base64.b64decode(s,validate=True))==read(file),'original report')
def reports(version):
    v=version
    need(v in ('562','883'),'input')
    build=data('build'+v+'-terminal');first=data('query'+v+'-actions');inputs=data('action-inputs'+v);post=data('post-'+v)
    latest=data('supplement-'+v);model=data('model-'+v);trace=data('projection-'+v)
    envelope(v)
    basis=PRIVATE if v=='562'else JOINT
    need(build['state']=='terminal'and build['terminal']['rc']==0 and set(build['events']['completed'])==set(LABELS[:4]),'strict outcome')
    initial=first['summary'];primary=data('query-result-'+v)
    need(primary==initial and initial['exit']==0 and post['passed']and post['terminal']==sha(read('build'+v+'-terminal.json')),'primary outcome')
    need(post['end']<=latest['start']<=latest['end'] and latest['elapsed_ns']>0 and latest['nice']>=12,'order')
    need(latest['version']==v==trace['version']and latest['same_after']and latest['rc']==0,'completed')
    need(latest['script']==sha(read('declare.py'))and trace['script']==sha(read('project.py')),'supplementary collectors')
    need(trace['query']==sha(read('supplement-'+v+'.json'))and trace['source']==sha(read('module-evidence.json')),'trajectory')
    prev=latest['before'];need(prev['tree']==trace['workspace']==build['source']==initial['tree']==basis[1],'source tree')
    need(prev['terminal']==post['terminal'] and prev['primary']==sha(read('query-result-'+v+'.json'))and
        prev['model']==sha(read('model-'+v+'.json'))and prev['post']==sha(read('post-'+v+'.json')),'protected state')
    need(prev['original_files']==len(build['retained']),'primary receipts')
    old=initial['argv'];new=latest['argv'];cut=old.index('aquery')
    expr='mnemonic("Rustc", set('+' '.join(LABELS)+'))'
    need(new==old[:cut+1]+[expr]+old[cut+2:]and '--nofetch'in new and '--lockfile_mode=error'in new,'only target expression changed')
    first_rows={x['label']:x for x in first['selected']}
    agent=LABELS[2];imports=model['observed'][agent]['imports']
    need(set(trace['libraries'])==set(prev['products'])==set(LABELS),'seven selected declarations')
    fields=data('module-evidence');changed=fields['inputs'][v]['selection']
    rows={};covered=set();literal=set();roots=[];active=set()
    for label in LABELS:
        row=trace['libraries'][label];lib=label.split(':')[-1]
        crate='codex_'+lib.replace('-','_')
        product=prev['products'][label];observed=product['materialized']
        need(row['archive']==product['path']and row['size']==observed['bytes']and row['digest']==observed['sha256'],'same artifact')
        need(row['crate']==[crate]and row['configuration']==build['events']['completed'][agent]['configuration'],'crate and configuration')
        need(not row['has_test_mode']and not row['has_test_cfg'],'ordinary command')
        need(all(digest(row[k])for k in ['action','arguments','input_digest','digest']),'fingerprints')
        if lib in MAIN:
            initial_row=first_rows[label]
            need(row['arguments']==initial_row['argv_sha256']and row['input_digest']==inputs['selected'][label]['input_set'],'same arguments and declared inputs')
            need('bazel-out/local_linux-fastbuild/bin/'+initial_row['output']==row['archive']and initial_row['materialized']==observed,'primary output')
        else:
            need(imports[crate]['declared']and imports[crate]['path']==row['archive']and imports[crate]['materialized']==observed,'direct Agentd input')
        need(set(row['matched']).issubset(fields['paths'])and all(changed[k]==z for k,z in row['matched'].items()),'changed source identity')
        need(set(row['literal'])<=set(fields['paths'])and set(row['roots'])<=set(fields['roots']),'bounded projection')
        covered.update(row['matched']);literal.update(row['literal']);roots+=row['roots']
        if row['entry_in_argv']:active.add(lib)
        rows[lib]=dict(declared=row['count'],under_src=row['direct_rust_files'],matched=sorted(row['matched']),literal=row['literal'],
            explicit_cfg_count=row['explicit_cfg_count'],argfile_references=row['argument_file_count'],kind=row['kinds'])
    return dict(commit=basis[0],tree=basis[1],started=latest['start'],ended=latest['end'],raw_actions=len(trace['actions']),scope=rows,
        root_inputs=sorted(set(roots)),crate_roots_in_args=sorted(active),delta_in_declared_inputs=sorted(covered),
        delta_in_literals=sorted(literal),absent_from_declared_inputs=sorted(set(fields['paths'])-covered),
        runtime_dispatch_verified=False,analysis_only=True,production_activation=False)
def compare():
    x=data('projection-562')['libraries'];y=data('projection-883')['libraries']
    return {label.split(':')[-1]:dict(same_output=x[label]['digest']==y[label]['digest'],
       byte_change=y[label]['size']-x[label]['size'],same_arguments=x[label]['arguments']==y[label]['arguments'],
       same_input_paths=x[label]['input_digest']==y[label]['input_digest'],
       added_delta_inputs=sorted(set(y[label]['matched'])-set(x[label]['matched'])),
       changed_delta_inputs=sorted(k for k in set(y[label]['matched'])&set(x[label]['matched']) if y[label]['matched'][k]!=x[label]['matched'][k]))for label in LABELS}
def analyze(mode):
    source=inspect();need(source==data('module-report'),'same module proof')
    out=dict(source_delta=[len(source[k])for k in ['added','changed']],production_activation=False)
    if mode=='source':return out
    out['prior']=reports('562')
    if mode=='both':
        out['joined']=reports('883');out['delta']=compare()
    return out
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['source','prior','both'],default='both')
    print(json.dumps(analyze(ap.parse_args().mode),sort_keys=True,indent=1))
