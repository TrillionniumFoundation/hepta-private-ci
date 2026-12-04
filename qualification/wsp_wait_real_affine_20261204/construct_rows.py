from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import hashlib, io, json, math, struct, tarfile

ARCHIVE_SHA='c05c7610f2a31e0a095d86c66ec5b69250aa78bb3aec58524dff4a0fff47cf32'
CASES=('trained_b','compiled_b')
EPS=F(1,2**20)
TERMINAL=(0,4,5)

def require(x,message):
    if not x: raise ValueError(message)

def sha(b): return hashlib.sha256(b).hexdigest()

def words(value,count):
    raw=bytes.fromhex(value)
    require(len(raw)==count*8,'wrong word count')
    out=struct.unpack('<'+'d'*count,raw)
    require(all(math.isfinite(x) for x in out),'nonfinite native word')
    return [F.from_float(x) for x in out]

def read_archive(path):
    raw=Path(path).read_bytes()
    require(len(raw)==672711 and sha(raw)==ARCHIVE_SHA,'archive identity')
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        for m in t:
            p=PurePosixPath(m.name)
            require(m.isfile() and not p.is_absolute() and '..' not in p.parts and m.name not in files,'unsafe archive')
            require(m.size<=10_000_000,'oversized member')
            files[m.name]=t.extractfile(m).read()
    pins=json.loads(files['MEMBERS.json'])['files']
    require(set(files)==set(pins)|{'MEMBERS.json'},'member set')
    for n,pin in pins.items():
        require(len(files[n])==pin['bytes'] and sha(files[n])==pin['sha256'],'member hash')
    return files

def construct(files,case):
    inputs=json.loads(files['PROOF_INPUTS.json'])
    name='recovery/'+case+'_worker/EXACT_VERIFICATION.json'
    old=json.loads(files[name])
    anchor=words(inputs['q147_anchor_f64_le_hex'],147)[:49]
    require(old['case']==case and len(old['witness_rows'])==50,'case or support size')
    result=[]
    for item in old['witness_rows']:
        context=item['semantic_context']; target=context['target']; ident=str(context['hidden_id'])
        binding=inputs['hidden_subset'][ident]; native=binding['native_cases'][case]
        require(target['hidden_id']==int(ident) and binding['hidden_hex']==context['hidden_hex'],'hidden binding')
        h=words(binding['hidden_hex'],49)
        require(h[-1]==1 and all(abs(x)<=1 for x in h),'hidden/bias range')
        expected=inputs['baseline_checkpoint' if case=='trained_b' else 'compiled_b_checkpoint']['sha256']
        require(native['candidate_sha256']==expected,'fixed B identity')
        score=words(native['scores_hex'],6); legal=native['legal']
        require(len(legal)==6 and legal[1] and all(legal[a] for a in TERMINAL),'legal comparison')
        terminal=max(TERMINAL,key=lambda a:(score[a],-a)); T=score[terminal]
        require(terminal==target['terminal'] and T==F.from_float(target['terminal_score']),'terminal identity')
        oracle={int(a):(F(v['lo']),F(v['hi'])) for a,v in target['oracle_q'].items()}
        require(set(oracle)=={terminal}|{a for a in (1,2,3) if legal[a]},'oracle action set')
        require(all(lo<=hi for lo,hi in oracle.values()),'oracle interval order')
        chosen=target['target']
        require(chosen in (1,terminal),'support not WAIT/terminal')
        gap=oracle[chosen][0]-max(v[1] for a,v in oracle.items() if a!=chosen)
        require(gap>=F(target['unique_gap_lower'])>EPS,'target not unique by epsilon')
        sign=F(-1 if chosen==1 else 1)
        a=[sign*x for x in h]; b=sign*T
        stored={int(j):F(v) for j,v in item['coefficients'].items()}
        require(stored=={j:x for j,x in enumerate(a) if x},'old row is not WAIT-only comparison')
        u,eta=F(1,2**53),F(1,2**1074)
        size=sum(abs(x)*(abs(w)+16) for x,w in zip(h,anchor))
        require(size<2**100,'old error envelope overflow')
        error=(98*u*size+98*eta)/(1-98*u)
        require(error==F(context['errors_rederived']['1'])==F(target['native_error_upper']['1']),'old error envelope')
        require(F(item['rhs'])==b-sum(x*w for x,w in zip(a,anchor))+error,'old-to-real row lineage')
        result.append({'row_id':item['row'],'hidden_id':int(ident),'domain':binding['domain'],'ordinal':binding['ordinal'],
                       'state':binding['state'],'target':chosen,'terminal':terminal,'hidden_hex':binding['hidden_hex'],
                       'terminal_score_fraction':str(T),'unique_gap_lower':str(gap),
                       'a':[str(x) for x in a],'b':str(b)})
    require(len({r['row_id'] for r in result})==50,'duplicate support row')
    require([r['row_id'] for r in result]==sorted(r['row_id'] for r in result),'support order changed')
    payload=json.dumps(result,sort_keys=True,separators=(',',':')).encode()
    return result, {'archive_sha256':ARCHIVE_SHA,'proof_inputs_sha256':sha(files['PROOF_INPUTS.json']),
                    'original_certificate_sha256':sha(files[name]),'real_rows_sha256':sha(payload)}
