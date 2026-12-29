"""Source-only projection. Never execute the inspected work tree or its archived test programs."""
import hashlib,json,pathlib,re,gzip,sys
from collections import Counter
P=pathlib.Path(__file__).resolve().parent
D='research/cell_system_review_20261229/typed_update/'
PIN='4c90007f19c2abfa6f0b737a3f97f49880489af68f29681e997ac89ea24c05f1'
def ck(ok,n):
    if not ok:raise ValueError(n)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob %d\x00'%len(b)+b).hexdigest()
def measure(b):return dict(bytes=len(b),sha256=sha(b))
def reversal(new,diff):
    lines=new.splitlines(keepends=True)
    d=diff.splitlines(keepends=True)
    out=[];seen=0;count=0
    ck(d[0].startswith(b'--- before/') and d[1].startswith(b'+++ after/'),'header')
    pos=2
    while pos<len(d):
        i,l,j,n=map(int,re.fullmatch(rb'@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n',d[pos]).groups())
        pos+=1
        ck(j-1>=seen,'ascending')
        out+=lines[seen:j-1]
        ck(len(out)==i-1,'old position')
        left=[];right=[]
        while pos<len(d)and not d[pos].startswith(b'@@'):
            row=d[pos];pos+=1
            ck(row[0] in b'+- ','line')
            if row[0]!=43:left.append(row[1:])
            if row[0]!=45:right.append(row[1:])
        ck(len(left)==l and len(right)==n and right==lines[j-1:j-1+n],'hunk')
        seen=j-1+n;out+=left;count+=1
    return b''.join(out+lines[seen:]),count
def project(base,tree):
    raw=(base/'index.json').read_bytes()
    ck(sha(raw)==PIN,'index')
    records=json.loads(raw)
    ck(len(records)==len({f['path']for f in records})==135,'files')
    for f in records:
        x=(base/f['path']).read_bytes()
        ck(len(x)==f['size'] and git(x)==f['sha'],'object')
    def get(n):return (base/D/n).read_bytes()
    def obj(n):return json.loads(get(n+'.json'))
    before,final,run=map(obj,['TESTED_SOURCE','FINAL_SOURCE','VALIDATION_RESULT'])
    ck(before['base_commit']==run['base_commit'] and before['files']==run['source_before'] and
       final['files']==run['source_after'] and run['tested_source_unchanged'],'tested identities')
    ck(len(run['changed_by_fix_fmt'])==1 and not run['unowned_changed_paths'] and not run['tests_after_fix_fmt'],'scope')
    changed=run['changed_by_fix_fmt'][0]
    ck(changed.endswith('/cell_update_typed_journal_tests.rs'),'format target')
    rows={}
    for k in final['files']:
        actual=(tree/k).read_bytes()
        ck(measure(actual)==final['files'][k],'published input')
        old=actual
        if k==changed:old,nh=reversal(actual,get('FORMATTING.diff'))
        ck(measure(old)==before['files'][k],'preformat')
        rows[k]=dict(old=measure(old),final=measure(actual),blob=git(actual))
    logs={};transcripts={}
    for entry in obj('LOG_MANIFEST')['logs']:
        file=entry['path'];c=get(file);b=gzip.decompress(c)
        ck(len(c)==entry['compressed_bytes'] and sha(c)==entry['compressed_sha256'],'gzip')
        ck(len(b)==entry['public_bytes'] and sha(b)==entry['public_sha256'],'public')
        logs[file]=dict(packed=measure(c),published=measure(b))
        transcripts[file]=b.decode()
    tx=transcripts['typed_update_test_stderr.log.gz']
    ck('Starting 366 tests across 7 binaries' in tx and run['test_summary']['summary_line'] in tx,'summary')
    events=re.findall(r'(?m)^\s*PASS\s+\[\s*([.0-9]+)s\]\s+\(\s*(\d+)/366\)\s+codex-hepta-neuron(?:::(\S+))?\s+(\S+)\s*$',tx)
    lib=sorted(k for _,_,m,k in events if not m)
    listing=''.join(k+': test\n' for k in lib).encode()
    stamps=[[int(i),m or 'library',sha(k.encode()),int(round(float(s)*1000))]for s,i,m,k in events]
    return dict(commit='04ff6e557e95ea0217061eab5fe9c6e21edc96fa',base=run['base_commit'],
        index=PIN,versions=len(records),total=sum(f['size']for f in records),
        code=[f['path']for f in records if f['path'].startswith('codex-rs/')],hunks=nh,source=rows,
        tested=run['tested_source_set_sha256'],final=run['final_source_set_sha256'],
        passage=[dict(stage=k['phase'],rc=k['exit_code'],seconds=k['wall_seconds'])for k in run['commands']],
        reran_after_format=run['tests_after_fix_fmt'],summary=run['test_summary'],logs=logs,
        lib_listing=measure(listing),passed=stamps)
if __name__=='__main__':
    print(json.dumps(project(*map(pathlib.Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
