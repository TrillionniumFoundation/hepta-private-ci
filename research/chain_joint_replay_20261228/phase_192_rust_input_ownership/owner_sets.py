"""Read selected Cargo-generated Bazel metadata, then match projected Rust source sets by archive."""
from pathlib import Path
import ast,base64,json,re,sys,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from declare import clock,qualify,selection,read,pin
def emit(c,name,record):
    out=HERE/(name+'.json')
    packet=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
    c.write(out,packet)
    print('OWNERS',c.shex(packet),base64.b64encode(zlib.compress(packet,9)).decode())
def metadata(c):
    f=c.D/'out/external/rules_rs++crate+crates/data.bzl'
    raw=f.read_bytes();mod=ast.parse(raw)
    assignment,=mod.body
    c.need(ast.unparse(assignment.targets[0])=='DEP_DATA' and isinstance(assignment.value,ast.Dict),'generated metadata')
    selected={q[2:].split(':')[0]for q in selection(c)}
    fields={};lines=raw.splitlines(keepends=True)
    for key,value in zip(assignment.value.keys,assignment.value.values,strict=True):
        name=ast.literal_eval(key)
        if name not in selected:continue
        c.need(name not in fields and key.lineno==value.end_lineno,'one record per selected package')
        line=lines[key.lineno-1]
        c.need(not re.search(rb'/(?:home|Users)/|(?i:authorization:|[?&]token=)',line),'bounded generated excerpt')
        fields[name]=dict(line=key.lineno,bytes=base64.b64encode(line).decode())
    c.need(set(fields)==selected and f.read_bytes()==raw,'selected generated records')
    return dict(rows=fields,generated=dict(bytes=len(raw),sha256=c.shex(raw)),lines=len(lines))
def projection(c,v):
    out=HERE/('extra-'+v)
    job=read(out/'result.json');proof=read(out/'projection.json')
    command=out/'query.json';raw=read(command)
    c.need(job['rc']==0 and job['same_after']and job['query']==pin(c,command)and proof['query']==c.sh(out/'result.json'),'supplement')
    def index(k):return {str(row['id']):row for row in raw[k]}
    sets=index('depSetOfFiles');parts=index('pathFragments');art=index('artifacts')
    def path(n):
        token=art[str(n)]['pathFragmentId'];chain=[]
        while token:
            part=parts[str(token)];chain.append(part['label']);token=part.get('parentId')
        return '/'.join(reversed(chain))
    def sig(x):return c.shex(json.dumps(x,sort_keys=True,separators=(',',':')).encode())
    lookup={l['action']:k for k,l in proof['libraries'].items()}
    results={}
    for action in raw['actions']:
        h=sig(action)
        if h not in lookup:continue
        owner=lookup[h];group=proof['libraries'][owner];prefix=owner[2:].split(':')[0]+'/'
        stack=list(map(str,action['inputDepSetIds']));visited=set();files=set()
        while stack:
            i=stack.pop()
            if i in visited:continue
            visited.add(i);data=sets[i];files.update(path(t)for t in data.get('directArtifactIds',[]))
            stack.extend(map(str,data.get('transitiveDepSetIds',[])))
        rust=sorted(p for p in files if p.startswith(prefix+'src/')and p.endswith('.rs'))
        c.need(len(files)==group['count']and sig(sorted(files))==group['input_digest']and len(rust)==group['direct_rust_files'],'raw closure')
        c.need(owner not in results and owner in selection(c),'unique owner')
        results[owner]=dict(action=h,inputs=sig(sorted(files)),sources=rust,digest=sig(rust))
    c.need(set(results)==set(selection(c)),'all selected actions')
    return dict(artifacts=c.sh(command),projection=c.sh(out/'projection.json'),actual=results)
def collect(v,phase):
    c=qualify(v)
    c.need(phase in ('metadata','actions') and c.sh(HERE/'declared-tree.json')=='0100045de1d45c0d714f60aaaf3e8f0e48dbe90abae2b042e24273c9d107cac5','bound physical census')
    item=dict(when=clock(),phase=phase,version=v,script=c.sh(Path(__file__)),census=c.sh(HERE/'declared-tree.json'),workspace=c.EXPECTED)
    current=metadata(c)
    if phase=='metadata':
        item['observed']=current
    else:
        first=HERE/('owner-metadata-'+v+'.json')
        c.need(read(first)['observed']==current,'same generated metadata')
        item['observed']=projection(c,v)
        item['metadata']=c.sh(first)
    emit(c,'owner-'+phase+'-'+v,item)
if __name__=='__main__':collect(*sys.argv[1:])
