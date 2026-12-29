"""Independently recompute seven source sets and the terminal aquery comparison."""
from pathlib import Path,PurePosixPath as P
import sys,re,ast,base64,zlib,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,obj,sha,need,tree,lookup,rewrite,direction,front,PRIVATE,JOINT,path_ok
from check_module import inspect,AG,ND
from verify import LABELS
def sig(items):return sha(json.dumps(items,separators=(',',':'),sort_keys=True).encode())
def envelope(k,label):
    job=data(k+'-job')
    need(job['host']=='rog'and job['state']=='succeeded'and job['exit']==0,'native capture')
    tag,h,token=job['output'].split()
    need(tag==label and h==sha(read(k+'.json'))and zlib.decompress(base64.b64decode(token,validate=True))==read(k+'.json'),'original record')
    return data(k)
def subtree(rows):
    folders={'.':{}}
    for key,value in rows.items():
        p=P(key)
        need(path_ok(key)and value[0]in ['100644','100755'],'plain files')
        for q in p.parents:folders.setdefault(str(q),{})
        folders[str(p.parent)][p.name]=value
    for name in sorted(folders,key=lambda k:-len(P(k).parts)):
        h=tree(folders[name]);q=P(name)
        if name=='.':return h
        need(q.name not in folders[str(q.parent)],'unique subtree')
        folders[str(q.parent)][q.name]=['40000',h]
    raise ValueError('root')
def census():
    summary=inspect();need(summary==data('module-report'),'prior source proof')
    j=envelope('declared-tree','TREE')
    need(j['script']==sha(read('declared_tree.py'))and j['start']<=j['end'],'capture script')
    need(j['packages']==[k.split(':')[-1]for k in LABELS],'library set')
    a=direction(0);b=direction(1);original=data('precursor');edits={q:original.get(q)for q in a}
    edits[AG+'lib.rs']=b[AG+'lib.rs']
    nodes=front()
    root,previous=rewrite(nodes,edits)
    need(root==PRIVATE[1]and set(j['delta'])==set(summary['added']+summary['changed']),'physical package delta')
    sources={h:zlib.decompress(base64.b64decode(body,validate=True))for h,body in j['source'].items()}
    need(all(obj('blob',raw)==h for h,raw in sources.items()),'retained build declarations')
    seen=set();primary={};files={}
    for version,loc,tree_id in [('562',previous,PRIVATE[1]),('883',nodes,JOINT[1])]:
        meta=j['observations'][version]
        need(meta['root']==tree_id and meta['pins']==sha(read('inputs'+version+'.json')),'full source binding')
        rows=j['prior'].copy()
        if version=='883':rows.update(j['delta'])
        need(rows['defs.bzl']==lookup(loc,'defs.bzl'),'root macro blob')
        seen.add(rows['defs.bzl'][1])
        tally=1;output={}
        for name in j['packages']:
            key='codex-rs/'+name+'/'
            group={p[len(key):]:v for p,v in rows.items() if p.startswith(key)}
            fingerprint=subtree(group)
            need(lookup(loc,key[:-1])==['40000',fingerprint],'package root '+name)
            need(all(not (q.endswith(('/BUILD','/BUILD.bazel'))or q.startswith('.bazelignore'))for q in group),'no nested packages')
            need('src/lib.rs'in group,'crate root')
            path=key+'BUILD.bazel';entry=rows[path][1];seen.add(entry)
            primary[path]=sources[entry]
            output[name]=group;tally+=len(group)
        need(tally==len(rows),'all entries included')
        files[version]=output
    need(seen==set(sources),'no unrelated build files')
    primary['defs.bzl']=sources[j['prior']['defs.bzl'][1]]
    return files,primary
def formulas(raw):
    tree=ast.parse(raw['defs.bzl']);fn,=[x for x in tree.body if isinstance(x,ast.FunctionDef)and x.name=='codex_rust_crate']
    defaults={a.arg:b for a,b in zip(fn.args.args[-len(fn.args.defaults):],fn.args.defaults,strict=True)}
    need(all(ast.literal_eval(defaults[k])==value for k,value in [('crate_srcs',None),('crate_features',[]),('proc_macro',False)]),'macro defaults')
    def assigns(name):
        expression,=[n for n in ast.walk(fn)if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)and n.targets[0].id==name]
        return expression
    values={'crate_data':'DEP_DATA.get(native.package_name())','binaries':'crate_data["binaries"]',
        'lib_srcs':'crate_srcs or native.glob(["src/**/*.rs"], exclude=binaries.values(), allow_empty=True)',
        'lib_rule':'rust_proc_macro if proc_macro else rust_library'}
    locations={}
    for name,formula in values.items():
        node=assigns(name)
        need(ast.dump(node.value)==ast.dump(ast.parse(formula,mode='eval').body),'macro expression '+name)
        locations[name]=node.lineno
    choices=[n for n in ast.walk(fn)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='lib_rule']
    call,=[n for n in choices if not any(k.arg=='testonly' for k in n.keywords)]
    test,=[n for n in choices if any(k.arg=='testonly' and ast.literal_eval(k.value) is True for k in n.keywords)]
    need(len(choices)==2 and any(k.arg=='name' and isinstance(k.value,ast.Name) and k.value.id=='unit_test_library' for k in test.keywords),'distinguish test-only library')
    locations['test_only_call']=test.lineno
    args={k.arg:k.value for k in call.keywords}
    need(all(isinstance(args[k],ast.Name)and args[k].id==v for k,v in [('srcs','lib_srcs'),('name','name'),('crate_name','crate_name'),('crate_features','crate_features')]),'macro library parameters')
    locations['library_call']=call.lineno
    entries={}
    for label in LABELS:
        path=label[2:].split(':')[0];name=label.split(':')[-1]
        body=ast.parse(raw[path+'/BUILD.bazel'])
        calls=[s.value for s in body.body if isinstance(s,ast.Expr)and isinstance(s.value,ast.Call)and isinstance(s.value.func,ast.Name)]
        imports=[s for s in calls if s.func.id=='load' and ast.literal_eval(s.args[0])=='//:defs.bzl']
        need(any('codex_rust_crate'in [ast.literal_eval(n)for n in s.args[1:]]for s in imports),'macro import')
        x,=[s for s in calls if s.func.id=='codex_rust_crate']
        kw={n.arg:n.value for n in x.keywords}
        need(not x.args and None not in kw and not set(kw)&{'proc_macro','crate_srcs','crate_features'},'uses defaults')
        need(ast.literal_eval(kw['name'])==name and ast.literal_eval(kw['crate_name'])=='codex_'+name.replace('-','_'),'target mapping')
        entries[name]=x.lineno
    return dict(formulas=locations,calls=entries)
def metadata(v):
    label='owner-metadata-'+v;j=envelope(label,'OWNERS')
    need(j['version']==v and j['phase']=='metadata'and j['script']==sha(read('owner_sets.py'))and j['census']==sha(read('declared-tree.json')),'metadata capture')
    need(j['workspace']==data('inputs'+v)['source_tree'],'generated workspace')
    meta=j['observed'];seen=set();bins={}
    for name,row in meta['rows'].items():
        need(0<row['line']<=meta['lines']and row['line']not in seen,'independent generated rows')
        seen.add(row['line'])
        text=base64.b64decode(row['bytes'],validate=True).decode()
        need(len(text.splitlines())==1,'one package metadata line')
        full=ast.literal_eval('{'+text+'}')
        need(set(full)=={name},'package ID')
        targets=full[name]['binaries'];values=list(targets.values())
        need(len(set(values))==len(values)and all(path_ok(p)and p.startswith('src/')and p.endswith('.rs')for p in values),'ordinary binary paths')
        bins[name]=targets
    need(set(bins)=={q[2:].split(':')[0]for q in LABELS},'all seven records')
    return bins
def static(v,inventory):
    binaries=metadata(v);rows={};assigned={};census=data('declared-tree');delta=set(census['delta'])
    for label in LABELS:
        path=label[2:].split(':')[0];lib=label.split(':')[-1];group=inventory[lib]
        all_sources={q for q in group if q.startswith('src/')and q.endswith('.rs')}
        removed=set(binaries[path].values())
        need(removed<=all_sources and 'src/lib.rs'not in removed,'actual excluded binaries')
        selected=sorted(path+'/'+q for q in all_sources-removed)
        need(not any(p in assigned for p in selected),'one owner per private source')
        assigned.update({q:lib for q in selected})
        rows[lib]=dict(all_rust=len(all_sources),excluded=binaries[path],declared=len(selected),
            digest=sig(selected),incoming=sorted(delta.intersection(selected)))
    missing=sorted(delta-set(assigned))
    need(missing==sorted([ND+'bin/ndu-modality-portfolio.rs']+([]if v=='883'else[AG+'research_joint_portfolio.rs',AG+'research_joint_portfolio_tests.rs'])),'incoming source partition')
    return dict(owners=rows,scope_count=len(assigned),excluded_count=sum(len(b)for b in binaries.values()),delta_outside=missing,
        cfg_test_file_in_glob=AG+'research_joint_portfolio_tests.rs'in assigned),assigned
def action(v,assigned):
    record=envelope('owner-actions-'+v,'OWNERS')
    need(record['version']==v and record['script']==sha(read('owner_sets.py'))and record['phase']=='actions'and record['census']==sha(read('declared-tree.json')),'action capture')
    need(record['metadata']==sha(read('owner-metadata-'+v+'.json'))and record['workspace']==data('inputs'+v)['source_tree'],'generated metadata unchanged')
    obs=record['observed'];ref=data('projection-'+v)
    need(obs['projection']==sha(read('projection-'+v+'.json'))and obs['artifacts']==data('supplement-'+v)['query']['sha256'],'analysis binding')
    need(set(obs['actual'])==set(LABELS),'all declarations')
    matched={};groups=0
    for k,row in obs['actual'].items():
        n=k.split(':')[-1];selected=row['sources'];prior=ref['libraries'][k]
        need(prior['action']==row['action']and prior['input_digest']==row['inputs'],'same input closure')
        need(len(selected)==prior['direct_rust_files']and selected==sorted(set(selected))and row['digest']==sig(selected),'action source rows')
        need(selected==sorted(q for q,t in assigned.items()if n==t),'exact matched source set '+n)
        matched.update({p:n for p in selected});groups+=1
    need(assigned==matched,'full partition')
    return dict(owner_actions=groups,exact_source_set_matches=len(matched),runtime_verified=False)
def analyze(mode):
    inventory,raw=census();result=dict(macro=formulas(raw),production_activation=False)
    for index,v in enumerate(['562','883']):
        if mode!='both'and index==1:break
        scope,assigned=static(v,inventory[v]);result[v]=scope
        if mode!='source':scope['action_match']=action(v,assigned)
    return result
if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--mode',choices=['source','prior','both'],default='both')
    print(json.dumps(analyze(ap.parse_args().mode),sort_keys=True,indent=1))
