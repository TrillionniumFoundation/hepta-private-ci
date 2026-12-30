"""Reference-only conversion and independent desktop runtime check."""
import json,sys,time,hashlib,subprocess,struct
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import film_predict as base
from mq_facts import check
PINS=['9c921faab7f8a80435cc0859592e732b4cd630d7e0ad1ce0f35cecf80694ebfc',
      '6dc4f509ddfb814f0749778500f44b20facd9e7816743900a69a69677918b1b2',
      '6a39a34576f6a20b07ca5330df11e9cbc7eb23ee2d8e6a9c978b3e52f64557c9']
BINARY='14428a6a861972d071f468ca4198d0403bbac01792e94dfaf5106d2aabbb4d30'

def ids(folder):
    names=set()
    for edge in base.read(folder,'kb.txt'):
        x,r,y=edge.split('|')
        names.update((x,y))
    return {s:i for i,s in enumerate(sorted(names),1)}
def reference(folder,old):
    code=ids(folder)
    index=[]
    for name,pin,writes in zip(['parent','g1','g4'],PINS,[0,3322,3327]):
        p=old/(name+'.jsonl')
        check(base.file(p)==pin,'reference')
        h=hashlib.sha256()
        m=0
        with p.open('rb') as f:
            for i,row in enumerate(f):
                result=[code[q] for q in json.loads(row)]
                h.update(struct.pack('>II',i,len(result)))
                h.update(struct.pack('>'+str(len(result))+'I',*result))
                m+=bool(result)
        check(i+1==78186,'size')
        index.append(f'{h.hexdigest()}-{m}-{writes}')
    return index
def run(folder,binfile,old,out):
    check(base.file(binfile)==BINARY,'weight stream')
    out.mkdir(mode=0o700)
    files=[HERE/n for n in ['Film.java','FilmDesk.java']]
    subprocess.run(['javac','-encoding','UTF-8','-d',out,*files],check=True,timeout=60)
    t=time.monotonic()
    p=out/'desktop.bin'
    v=subprocess.run(['java','-Xmx600m','-cp',out,'org.hepta.cinema.FilmDesk',binfile,p],
        stdout=subprocess.PIPE,check=True,timeout=140)
    elapsed=time.monotonic()-t
    lines=v.stdout.decode().splitlines()
    record=reference(folder,old)
    check(lines==record+record[:1],'desktop consumer')
    return dict(tables=record,input=BINARY,sources={v.name:base.file(v)for v in files+[Path(__file__)]},
        restored=True,per_generation=78186,seconds=elapsed,desktop=base.file(p))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
