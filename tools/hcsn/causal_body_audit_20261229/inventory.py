"""Audit fixed public Git objects without executing any of their contents."""
from pathlib import Path
from collections import Counter
import json,gzip,re,sys,hashlib,io,zipfile,zlib,ast

HERE=Path(__file__).resolve().parent
GIANT='4f821e45183f41d8a9a2774639934742deb824aa'
RULES={
    'weights':r'weight[_ -]?(edit|writ|assign)|parameter[_ -]field|权重(编辑|直写|赋值)|参数场|PFT[-_ ]?v',
    'time':r'clock|elapsed|dt_min|renewal|hazard|时钟|连续时间',
    'host':r'(hepta[_ -])?(cell|neuron)[_ -](port|role|update|param|bundle|owner)|CellParameter|NeuronInference|宿主',
    'holdout':r'hold[_ -]?out|held[_ -]?out|留出|持出',
    'recovery':r'rollback|restore|revoke|crash|recover|回滚|撤销',
    'bounds':r'abstain|deny[_ -]?all|拒答|弃权|拒绝',
    'comparison':r'baseline|ablat|comparator|control[_ -]?arm|消融|对照|基线',
    'iteration':r'next[_ -]?use|self[_ -]?(improv|evol)|recursive[_ -]?self|自动进化|递归自|\bRSI\b',
    'size':r'(?<![a-z0-9])(?:0\.1b|0\.5b|1b|100m|500m|1000m)\b|billion[_ -]',
}
PAT={k:re.compile(p,re.I) for k,p in RULES.items()}


def check(v,label):
    if not v:raise ValueError(label)


def classify(name,b):
    if re.search(r'\.part[0-9]*$',name):return 'part',0,0,()
    if b.startswith(b'PK\x03\x04'):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            entries=[x for x in z.infolist() if not x.is_dir()]
            span=sum(x.file_size for x in entries)
            check(span<536870912,'container bound')
            if z.testzip() is not None:
                return 'invalid_archive',len(entries),span,()
            return 'archive',len(entries),span,()
    if b.startswith(b'\x1f\x8b'):
        count=0
        with gzip.GzipFile(fileobj=io.BytesIO(b)) as src:
            while True:
                data=src.read(1<<20)
                if not data:break
                count+=len(data)
                check(count<536870912,'gzip limit')
        return 'gzip',0,count,()
    if not b:return 'empty',0,0,()
    if bytes(1) in b:return 'binary',0,0,()
    try:raw=b.decode('utf-8')
    except UnicodeError:return 'binary',0,0,()
    suffix=Path(name).suffix.lower()
    kind='text'
    count=0
    if suffix=='.json':
        try:
            a=json.loads(raw)
            kind='json'
            if isinstance(a,(dict,list)):count=len(a)
        except (ValueError,RecursionError):kind='json_other'
    elif suffix=='.py':
        try:
            tree=ast.parse(raw)
            count=sum(isinstance(t,(ast.FunctionDef,ast.ClassDef,ast.AsyncFunctionDef)) for t in ast.walk(tree))
            kind='python'
        except (SyntaxError,ValueError,RecursionError):kind='python_other'
    return kind,count,raw.count(chr(10))+int(not raw.endswith(chr(10))),tuple(k for k,p in PAT.items() if p.search(raw))


def analyze(folder,paths,remote=None):
    records={}
    for row in paths.splitlines():
        h,n,p=row.split('\t')
        check(len(h)==40 and all(c in '0123456789abcdef' for c in h),'id')
        if h in records:
            check(records[h][0]==int(n),'size')
            continue
        if h==GIANT and remote and not (folder/h).exists():
            r=remote
            check(r['git']==h and r['size']==int(n) and r['integrity'],'secondary read')
            records[h]=[int(n),r['sha256'],'archive',r['entries'],r['size_unpacked'],[]]
            continue
        b=(folder/h).read_bytes()
        check(len(b)==int(n) and hashlib.sha1(b'blob '+n.encode()+bytes(1)+b).hexdigest()==h,'content '+h)
        kind,c,u,t=classify(p,b)
        records[h]=[int(n),hashlib.sha256(b).hexdigest(),kind,c,u,list(t)]
    return records


def describe(table):
    kinds=Counter(t[2] for t in table.values())
    topics=Counter(s for r in table.values() for s in r[5])
    return dict(files=len(table),bytes=sum(r[0] for r in table.values()),types=dict(sorted(kinds.items())),
        topics=dict(sorted(topics.items())),text_lines=sum(t[4] for t in table.values() if t[2] not in ('archive','gzip','invalid_archive')),
        archive_members=sum(t[3] for t in table.values() if t[2]=='archive'),
        expanded_bytes=sum(t[4] for t in table.values() if t[2] in ('archive','gzip','invalid_archive')),
        python_definitions=sum(t[3] for t in table.values() if t[2]=='python'),
        weights_comparison_and_holdout=sum({'weights','comparison','holdout'}<=set(t[5]) for t in table.values()),
        host_recovery_and_iteration=sum({'host','recovery','iteration'}<=set(t[5]) for t in table.values()))


if __name__=='__main__':
    remote_path=HERE/'archive.json'
    remote=json.loads(remote_path.read_bytes()) if remote_path.is_file() else None
    records=analyze(Path(sys.argv[1]),(HERE/'paths.tsv').read_text(),remote)
    (HERE/'objects.json').write_text(json.dumps(records,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(describe(records),indent=2))
