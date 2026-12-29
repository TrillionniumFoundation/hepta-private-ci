"""Copy protocol test evidence without absolute directory names or ambient build environment."""
from pathlib import Path
import sys,json,os,base64,zlib,re,collections
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from preflight import need,sha,write,dump,fileinfo,emit,setup,utc
ITEMS={'source':['proof.json','staged.json','formatted.rs','inputs.json','dev.log','staged.log','gate-before.json','compiles.jsonl'],
       'tests':['order.log','grid.log','binary.json'],
       'owner':['timeline.jsonl','test-link.log','test-lint.log']}
def safe(b):
    need(not any(v in b for v in [b'/home/',b'/Users/',b'authorization:',b'?token=']), 'bounded public fields')
def visit(group):
    setup()
    items={}
    if group=='source':
        failures={}
        for k in ['native-build.log','native-recheck.log','native-local.log']:
            src=D/k
            txt=src.read_text(errors='replace')
            counters=collections.Counter(re.findall(r'dirty: ([A-Za-z]+)',txt))
            names=re.findall(r'could not compile \x60([^\x60]+)\x60',txt)
            require='No dependency compilation in this isolated verification'
            need(len(names)==1 and require in txt and 'exit status: 1' in txt,'guard failure')
            failures[k]=dict(raw=fileinfo(src),package=names[0],causes=counters,exit=101,guard_message=require)
        write('failed-summary.json',dump(failures))
        ITEMS[group].append('failed-summary.json')
    for name in ITEMS[group]:
        data=(D/name).read_bytes()
        safe(data)
        items[name]=dict(bytes=len(data),sha256=sha(data),body=base64.b64encode(zlib.compress(data,9)).decode())
    raw=dump(dict(group=group,exports=items,collector=sha(Path(__file__).read_bytes()),time=utc()))
    file='bundle-'+group+'.json'
    write(file,raw)
    emit(file,'EXPORT')
if __name__=='__main__':visit(sys.argv[1])
