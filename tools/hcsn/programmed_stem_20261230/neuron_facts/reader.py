"""Bounded command-line consumer. Stdin contains a JSON array of [subject,relation,...]."""
from contract import HERE,sha,need,json,pack,query,OUTCOMES
from replay import freeze
import build,subprocess,tempfile,sys
from pathlib import Path

def read(batch,exe,tmp):
    need(type(batch) is list and 1<=len(batch)<=24)
    packet=pack('<II',0,24)
    for row in batch:
        need(type(row) is list and 2<=len(row)<=5 and all(type(k) is int and 0<=k<=4095 for k in row))
        packet+=pack('<6H',*query(*row))
    packet+=bytes((24-len(batch))*12)
    with tempfile.TemporaryDirectory(dir=tmp) as scratch:
        v=json.loads(subprocess.check_output([exe],input=packet,cwd=scratch))
    need(v['input_sha256']==sha(packet) and v['authority']=='DENY_ALL' and v['external_actions']==0)
    out=[]
    for name,g,data in zip(('parent','hypothetical_child','restored'),(1,2,3),v['bounded'],strict=True):
        need(data['authority']=='DENY_ALL' and data['generation']==g and data['steps']==98)
        answers=[]
        for s,y,lo,hi in data['formal'][:len(batch)]:
            if s:
                need((y,lo,hi)==(0,28,28))
            else:
                need(0<=lo<28 and 0<=hi<28 and 1+lo+28*hi==y and 1<=y<=775)
            answers.append({'status':OUTCOMES[s],'node':y or None})
        out.append({'model':name,'tuple':data['tuple'],'answers':answers})
    need(out[0]['answers']==out[2]['answers'])
    return {'results':out,'authority':'DENY_ALL','actions':0}

def main():
    need(len(sys.argv)<=2)
    source=Path(sys.argv[1]).resolve() if len(sys.argv)==2 else None
    need(json.loads((HERE/'LOCK.json').read_bytes())==freeze())
    raw=sys.stdin.buffer.read(4097)
    need(len(raw)<=4096)
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        tmp=Path(folder)
        build.prepare(tmp,source)
        v=read(json.loads(raw),build.compile_native(tmp),tmp)
        print(json.dumps(v,separators=(',',':')))

if __name__=='__main__':
    main()
