"""Project changed private Rust paths onto the configured action declarations; no code generation."""
from pathlib import Path
import sys,json,re,base64,zlib,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import declare as d
def project(version):
    c=d.qualify(version);out=HERE/('extra-'+version)
    meta=d.read(out/'result.json');file=out/'query.json'
    c.need(meta['same_after']and meta['rc']==0 and meta['script']==c.sh(HERE/'declare.py'),'successful analysis')
    c.need(meta['query']==d.pin(c,file)and meta['log']==d.pin(c,out/'query.log'),'same query')
    selected=meta['before']['products']
    raw=d.read(file)
    def members(k):return {str(row['id']):row for row in raw[k]}
    fragments=members('pathFragments');artifacts=members('artifacts');targets=members('targets')
    sets=members('depSetOfFiles');configs=members('configuration')
    def path(a):
        result=[];key=artifacts[str(a)]['pathFragmentId']
        while key:
            x=fragments[str(key)];result.append(x['label']);key=x.get('parentId')
        return '/'.join(reversed(result))
    def inputs(a):
        result=set();seen=set();stack=list(map(str,a.get('inputDepSetIds',[])))
        while stack:
            k=stack.pop()
            if k in seen:continue
            seen.add(k);group=sets[k]
            stack.extend(map(str,group.get('transitiveDepSetIds',[])))
            result.update(path(t)for t in group.get('directArtifactIds',[]))
        return result
    def digest(o):return c.shex(json.dumps(o,sort_keys=True,separators=(',',':')).encode())
    def args(argv,name):
        for j,item in enumerate(argv):
            if item==name:yield argv[j+1]
            if item.startswith(name+'='):yield item.partition('=')[2]
    source=d.read(HERE/'module-evidence.json');paths=source['paths'];observed={};outputs=[]
    roots=source['roots']
    for action in raw['actions']:
        label=targets[str(action['targetId'])]['label']
        if label.startswith('@@//'):label=label[2:]
        if label.startswith('@//'):label=label[1:]
        c.need(label in selected,'declared target')
        product=selected[label];art=product['path']
        names=sorted(path(t)for t in action.get('outputIds',[]))
        outputs.append([label,action['mnemonic'],sorted(Path(x).suffix for x in names)])
        if art not in names:continue
        c.need(action['mnemonic']=='Rustc'and label not in observed and not action.get('paramFiles'),'chosen library')
        argv=action['arguments'];need=inputs(action)
        item=label.split(':')[-1];pkg='codex-rs/'+item+'/src/'
        literal=sorted({p for p in paths if any(p in s for s in argv)})
        declared=sorted(set(paths).intersection(need))
        actual={}
        for k in declared:
            file=c.S/k
            b=file.read_bytes();current=dict(bytes=len(b),sha256=c.shex(b),blob=c.obj('blob',b).hex())
            c.need(current==source['inputs'][version]['selection'][k],'same private file')
            actual[k]=current
        roots_seen=sorted(set(roots).intersection(need))
        c.need(d.pin(c,c.D/'out/execroot/_main'/art)==product['materialized'],'materialized product')
        observed[label]=dict(archive=art,size=product['materialized']['bytes'],digest=product['materialized']['sha256'],
            configuration=configs[str(action['configurationId'])].get('checksum'),action=digest(action),arguments=digest(argv),
            input_digest=digest(sorted(need)),count=len(need),direct_rust_files=sum(q.startswith(pkg)and q.endswith('.rs')for q in need),
            crate=list(args(argv,'--crate-name')),kinds=list(args(argv,'--crate-type')),roots=roots_seen,
            matched=actual,literal=literal,entry_in_argv=pkg+'lib.rs'in argv,
            has_test_mode='--test'in argv,has_test_cfg='test'in args(argv,'--cfg'),
            explicit_cfg_count=len(list(args(argv,'--cfg'))),argument_file_count=len(list(args(argv,'--arg-file'))))
    c.need(len(observed)==7 and set(observed)==set(selected),'all selected')
    report=dict(version=version,script=c.sh(Path(__file__)),source=c.sh(HERE/'module-evidence.json'),
        query=c.sh(out/'result.json'),actions=outputs,workspace=c.EXPECTED,libraries=observed)
    b=(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode()
    c.write(out/'projection.json',b)
    print('PROJECTION',c.shex(b),base64.b64encode(zlib.compress(b,9)).decode())
if __name__=='__main__':project(sys.argv[1])
