"""Read an immutable archive as a stream. Do not extract files or execute the sources."""
from collections import Counter,defaultdict
import hashlib,json,re,sys,tarfile,os
from pathlib import Path
PIN='f8348ee430fcb6ec201c673b10bda82125c4d060'
EXPECTED='284863d9d5b2afa1809f2b65aa89c7e060843c75b35eed23f8f8b3c45e41fd13'
WORDS=['AgentdIntelligenceInvocationProviderV1','with_intelligence_invocation_provider',
       'run_intelligence_with_durable_learning','submit_parameter_plasticity_v1',
       'AgentdCanonicalObjectiveMaterialV1','with_published_committed_intelligence_v1',
       'AgentdSelectedEvaluationPortV1','AgentdCommittedRunV1','NativeIntelligenceRunBinding',
       'propose_cell_update','ObjectiveSourceEnvelopeV1','LearningIterationCoordinatorV1',
       'CellParameterBundleOwnerV1','CellRoleV1','HeptaStem','Hcsn','HCSN']
TOPICS=[r'hcsn',r'parameter[_ -]?field|参数场',r'weight[_ -]?(edit|writ|assign)|权重(编辑|直写|赋值)',
        r'recursive[_ -]?self|\bRSI\b|递归自',r'(\bhia\b|\.hepta\b)',r'hepta[_ -]?(neuron|cell)|CellParameter|NeuronInference']
REG=[re.compile(s,re.I) for s in TOPICS]


def entries(path):
    with tarfile.open(path,'r|gz') as tf:
        for m in tf:
            if m.isdir():continue
            prefix,sep,p=m.name.partition('/')
            if not (sep and p and prefix.endswith(PIN) and m.size<32<<20):raise ValueError('name or size')
            if m.issym():b=m.linkname.encode()
            elif m.isfile():b=tf.extractfile(m).read()
            else:raise ValueError('type')
            yield p,b


def scan(data,index=None,partial=False):
    names=set()
    lines=[]
    seen={}
    rs=defaultdict(list)
    text_count=0
    total_lines=0
    bytes_total=0
    tags=Counter()
    rs_files=0
    outside=[]
    problem=None
    it=iter(data)
    while True:
        try:p,b=next(it)
        except StopIteration:break
        except (EOFError,tarfile.ReadError) as e:
            if not partial:raise
            problem=type(e).__name__
            break
        if p in names or '\t' in p or '\n' in p:raise ValueError('bad path')
        names.add(p)
        n=len(b)
        bytes_total+=n
        h=hashlib.sha1(b'blob %d\0'%n+b).hexdigest()
        lines.append(f'{h}\t{n}\t{p}\n')
        if p.startswith('codex-rs/') and p.endswith('.rs'):
            rs_files+=1
            for w in WORDS:
                word=w.encode()
                if word in b:rs[w].append([p,[j for j,row in enumerate(b.splitlines(),1) if word in row]])
        if h in seen:continue
        seen[h]=(n,hashlib.sha256(b).hexdigest())
        if bytes(1) in b:continue
        try:raw=b.decode()
        except UnicodeDecodeError:continue
        text_count+=1
        total_lines+=raw.count('\n')+int(bool(raw) and not raw.endswith('\n'))
        for j,pattern in enumerate(REG):
            if pattern.search(raw):
                tags[TOPICS[j]]+=1
                if j==0 and 'hcsn' not in p.lower():outside.append(h)
    table=''.join(sorted(lines)).encode()
    if index:index.write_bytes(table)
    digest=hashlib.sha256(table).hexdigest()
    by_sha=''.join(f'{h}\t{n}\t{s}\n' for h,(n,s) in sorted(seen.items()))
    sub=sorted(row for row in lines if row.split('\t')[2].startswith('codex-rs/'))
    return dict(pin=PIN,problem=problem,match=digest==EXPECTED,git_listing=digest,distinct_sha256_listing=hashlib.sha256(by_sha.encode()).hexdigest(),
        rs_all_paths=len(sub),rs_all_sha256=hashlib.sha256(''.join(sub).encode()).hexdigest(),
        paths=len(lines),bytes=bytes_total,objects=len(seen),unique_bytes=sum(row[0] for row in seen.values()),
        unique_text=text_count,text_lines=total_lines,tags=dict(tags),rs_paths=rs_files,rs={w:sorted(rs[w]) for w in WORDS},
        first_path_outside_hcsn=sorted(outside))


if __name__=='__main__':
    report=scan(entries(Path(sys.argv[1])),Path(sys.argv[2]) if len(sys.argv)>2 else None)
    print(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True))
    if not report['match']:raise SystemExit('mismatched path listing')
