"""Use the same answer record for four transports, spelling, whole words and explicit decline."""
import sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from speak import Speaker,pack,open_image,need,sha
from modal_words import Speaker as Words
from modal_voice import Voice

class Joined(Speaker):
    def __init__(self,cell):
        super().__init__(cell)
        self.letters=Voice()
        self.words=Words()
    def handle(self,o):
        if type(o)!=dict or o.get('op') not in ('render','catalogue'):
            return super().handle(o)
        include=o['op']=='render'
        d=super().handle(dict(o,op='spell' if include else 'digest'))
        speech={}
        for lane,organ in [('letters',self.letters),('words',self.words)]:
            try:msg=organ.from_answer(d,payload=include)
            except ValueError:continue
            speech[lane]=msg
        digests=[[k,m['head'],m['digest']] for k,m in speech.items()]
        record=[d['state'],d['lane'],o['text'],d['answer'],d['status'],d['relations'],
                d.get('link'),d['output'],digests]
        return dict(d,speech=speech,receipt=sha(pack(record)))
def main(deps,model,digest):
    need(model.stat().st_size<=8388608)
    data=model.read_bytes()
    need(sha(data)==digest)
    with open_image(deps.resolve(),data) as c:
        f=Joined(c)
        for _ in range(8192):
            line=sys.stdin.buffer.readline(1048577)
            if not line:break
            print(pack(f.dispatch(line)).decode(),flush=True)
            if len(line)>1048576:break
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
