"""Archive reader for the pre-declared unseen-tables split. No extraction or downloads."""
from infer import (HERE,ENGINE,LOCK,need,sha256,sys,json,forward,score,synthetic,selftest,digest)
import io,re,tarfile

PIN='e96b3957ce20c4aa619a1863cfd09cbc803fea0380b102e092b9ce1d215c8b84'
ROOT='WikiTableQuestions-7d455a5a707b96341ef72aff9428749d443d8aa9/'
SOURCE=ENGINE.parent/'data/wikitablequestions_7d455a.tar.gz'
SPLIT='pristine-unseen-tables'
QUESTIONS='data/'+SPLIT+'.tsv'
TAGS='tagged/data/'+SPLIT+'.tagged'


def unescape(s):
    return re.sub(r'\\([pn\\])',lambda m:{'p':'|','n':'\n','\\':'\\'}[m[1]],s)


def read_data(ar):
    index={}
    for m in ar:
        if m.name.startswith(ROOT) and m.isfile():
            key=m.name[len(ROOT):]
            need(key not in index)
            index[key]=m
    def fetch(k,expected=None):
        m=index[k]
        need(0<m.size<=16000000 and (expected is None or m.size==expected))
        blob=ar.extractfile(m).read()
        need(len(blob)==m.size)
        return blob
    raw=fetch(QUESTIONS,399870)
    lines=raw.decode('utf-8-sig').split('\n')
    labels=lines[0].rstrip('\r').split('\t')
    loc={k:labels.index(k) for k in ('id','utterance','context','targetValue')}
    records=[s.rstrip('\r').split('\t') for s in lines[1:] if s.rstrip('\r')]
    need(len(records)==4344 and all(len(z)>max(loc.values()) for z in records))
    ids=[z[loc['id']] for z in records]
    need(len(set(ids))==len(ids))
    prompts=[]
    for z in records:
        path=unescape(z[loc['context']])
        name=path[:-4]+'.tsv' if path.endswith('.csv') else path
        prompts.append((unescape(z[loc['utterance']]),name))
    hashes={}
    tables={}
    for key in sorted(set(k for q,k in prompts)):
        if not re.fullmatch(r'csv/\d+-csv/\d+\.tsv',key) or key not in index:
            tables[key]='missing',[],[]
            continue
        part=fetch(key)
        hashes[key]=sha256(part).hexdigest()
        entries=[line.rstrip('\r').split('\t') for line in part.decode('utf-8-sig').split('\n')]
        if entries[-1]==['']:entries.pop()
        reason,h,rows=None,[],[]
        if len(entries)<2:
            reason='empty'
        else:
            h=list(map(unescape,entries[0]))
            if len(h)>128 or len(entries)>100001 or any(len(x)>4096 for x in h):
                reason='oversize'
            elif any(len(z)!=len(h) for z in entries[1:]):
                reason='shape'
            else:
                rows=[list(map(unescape,z)) for z in entries[1:]]
        tables[key]=reason,h,rows
    notes=dict(archive=PIN,n=len(records),tables=len(tables),split=SPLIT,
               table_digest=digest(hashes),question_digest=sha256(raw).hexdigest())
    return prompts,tables,notes,(fetch,ids,records,loc)


def answers(meta):
    fetch,ids,records,loc=meta
    def items(s):
        return list(map(unescape,s.split('|')))
    source=fetch(TAGS,1330046)
    lines=source.decode('utf-8-sig').split('\n')
    header=lines[0].rstrip('\r').split('\t')
    i,j,k=map(header.index,('id','targetValue','targetCanon'))
    byid={}
    for line in lines[1:]:
        if not line.rstrip('\r'):continue
        fields=line.rstrip('\r').split('\t')
        need(len(fields)>max(i,j,k) and fields[i] not in byid)
        target=items(fields[j])
        canonical=items(fields[k])
        need(len(target)==len(canonical))
        byid[fields[i]]=target,canonical
    need(set(ids)==set(byid))
    truth=[(items(z[loc['targetValue']]),byid[key]) for key,z in zip(ids,records,strict=True)]
    return truth,dict(tagged_digest=sha256(source).hexdigest(),
                      tagged_raw_differences=sum(a!=b[0] for a,b in truth))


def replay():
    tests=dict(answer=selftest(),finite=synthetic())
    raw=SOURCE.read_bytes()
    need(len(raw)==60899304 and sha256(raw).hexdigest()==PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as ar:
        prompts,tables,details,sealed=read_data(ar)
        predicted,exclusions,notes=forward(prompts,tables)
        truth,tag=answers(sealed)
    return dict(schema='hepta.table_transfer.v1',lock=sha256(LOCK).hexdigest(),tests=tests,
                source=details,reference=tag,notes=notes,results=score(predicted,exclusions,truth),
                authority='DENY_ALL',sql_execution=False,external_actions=0)


if __name__=='__main__':
    need(len(sys.argv)==1)
    print(json.dumps(replay(),sort_keys=True,indent=1,allow_nan=False))
