"""Read-only projection from selected workspace files. The two native tests supply all observations."""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from binding import H, BASE, NEW, MAIN, REPEAT, PREFIX, original_sources, raw, doc
from model import require

TREE='d24e368386b7adad3c1a445a640aa65316685761'
SINGLE='PON_RECEIVER_ORDER '
FULL='GROWTH_PAYMENT_INCLUSIONS_V1 '
UTC=r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'
D=r'[0-9a-f]{64}'


def one(pattern, text):
    records = re.findall(pattern,text,re.M)
    require(len(records)==1,'single '+pattern[:36])
    return records[0]


def receipts(root, name):
    source=root/'runs'/(name+'.py')
    h=root/'runs'/(name+'.job')
    jobid=h.read_text().strip()
    receipt,=(root/'logs').glob(name+'-*.json')
    j=json.loads(receipt.read_bytes())
    require(j['job_id']==jobid and j['host']+'-'+j['tag']==name,'runner ID')
    return j['output'],dict(exit=j['exit'],state=j['state'],receipt_sha256=H(receipt.read_bytes()),
              job_sha256=H(jobid.encode()),source_sha256=H(source.read_bytes()))


def commands(log, names):
    require(re.findall('^begin (\\S+) '+UTC+'$', log,re.M)==names,'commands in order')
    result={}
    for name in names:
        rc,n,digest=one('^'+name+r' (\d+) (\d+) ('+D+r') ', log)
        result[name]=dict(rc=int(rc),size=int(n),sha256=digest)
    return result


def trees(log):
    return [[t,int(n),int(k)] for t,n,k in re.findall(
        r'^tree ([0-9a-f]{40}) (\d+) (\d+)$',log,re.M)]


def statuses(log):
    return [[int(n) for n in pairs] for pairs in re.findall(
        r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',log,re.M)]


def sanitize(content):
    out,n=re.subn(rb'(?m)^((?: +)Running unittests src/lib\.rs \()/(?:[^/\n]+/)+(trnm_pon_node-[0-9a-f]+\))$',
                  rb'\1<BUILD>/\2',content)
    require(n==1 and b'/home/' not in out and b'/Users/' not in out,'one normalized path')
    return out


def failed(root, key, number, assertion):
    output, info=receipts(root,key)
    source=(root/'runs'/(key+'.py')).read_text()
    require('  File "<stdin>", line '+str(number)+', in <module>\nAssertionError' in output and
            assertion in source.splitlines()[number-1], 'outer assertion')
    info.update(assertion_line=number,tests=statuses(output),trees=trees(output))
    return output,info


def capture(root):
    target=root/'order165'
    for name in ('order165-published.json','order165-review.json','batch157-published.json'):
        require((root/name).read_bytes()==raw(name),'publication source')
    first = original_sources(root)
    output, info = failed(root,'rog-s165order',88,"assert b'test result: ok. 5 passed;'")
    require(info['source_sha256']==first, 'first source')
    h, n, labels=one(r'^proof ('+D+r') (\d+) (\[.+\])$',output)
    stage=one(r'^stage (\w+) (\w+) (\w+) (\d+) (\w+)$',output)
    info.update(commands=commands(output,['dev','rustfmt','staged','format','one','all']),
                staged=list(stage), proof=dict(sha256=h,size=int(n),generations=json.loads(labels)))
    out1,missed=failed(root,'rog-s165more',71,"assert b'test result: ok. 1 passed;'")
    missed.update(commands=commands(out1,['twice']))
    out2,second=receipts(root,'rog-s165selected')
    for source, tag in [('extra','more'),('more','selected')]:
        extra=(target/(source+'.py')).read_bytes()
        require((root/'runs'/('rog-s165'+tag+'.py')).read_bytes().endswith(extra), 'dispatched runner')
        require(all(piece in extra.decode() for piece in (TREE,MAIN,REPEAT,'assert identity()==tree',
                'assert h==pin(exe.read_bytes())','--exact','--nocapture','--test-threads=1',
                "assert b'test result: ok. 1 passed;'in d", "data=(w/'one.log').read_text()")),
                'second executable and scope')
        require((b"['--ignored'] if label=='twice_selected'" in extra)==(tag=='selected'),'opt-in')
    program,digest=one(r'^EXE (trnm_pon_node-[a-f0-9]+) ('+D+r')$',out2)
    require(one(r'^EXE (trnm_pon_node-[a-f0-9]+) ('+D+r')$',out1)==(program,digest),'same executable')
    require(one(r'^verified (\w+) (\w+)$',out2)==(TREE,digest),'second executable closing check')
    second.update(commands=commands(out2,['twice_selected','order2']),trees=trees(out2),
                 executable=program,executable_sha256=digest,extra_source=H(extra),
                 repeat_match=one(r'^repeat_identity (\w+)$',out2),tests=statuses(out2))
    for filename in ('order.json','twice.log','twice_selected.log','order2.log'):
        require((target/filename).read_bytes()==raw(filename),'native original '+filename)
    out3,final=receipts(root,'rog-s165resume')
    script=(target/'resume.py').read_bytes()
    require((root/'runs'/'rog-s165resume.py').read_bytes().endswith(script)
            and all(piece.encode() in script for piece in (TREE,MAIN,REPEAT, '--exact','--include-ignored',
                     '--test-threads=1',"['cargo','clippy',*args,'--tests','--','-D','warnings']",
                      info['commands']['all']['sha256'])), 'final scope')
    final.update(commands=commands(out3,['selected','lint']),trees=trees(out3),tests=statuses(out3),
                 complete=one(r'^complete (\w+)$',out3))
    for label,event in [('all',info),('selected',final)]:
        b=(target/(label+'.log')).read_bytes()
        require(sanitize(b)==raw(label+'.log') and event['commands'][label]==dict(
            size=len(b),sha256=H(b),rc=0),'suite exact original')
    return dict(initial=info,skipped=missed,independent=second,resume=final)


if __name__=='__main__':
    root=Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parent
    print(json.dumps(capture(root),indent=2,sort_keys=True))
