"""Route the actual answer, not a user-supplied string, through a fresh four-channel renderer."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/'fact_port'),str(E)]
from serve import Family
from kernel import open_image,need,pack,parse,sha
from modal_spelling import Organ as First
from modal_child import Organ as Second

class Speaker(Family):
    def __init__(self,c):
        super().__init__(c)
        self.organs={'v1':First(),'v2':Second()}
    def handle(self,o):
        if type(o)!=dict or o.get('op') not in ('digest','spell'):return super().handle(o)
        query=o.copy()
        version=query.pop('output','v2')
        organ=self.organs[version]
        query['op']='query'
        d=super().handle(query)
        d['output']=version
        if d['status']!='hypothesis':return d
        try:m=organ.from_answer(d,payload=o['op']=='spell')
        except ValueError:
            return dict(d,media_status='unavailable')
        # Recompute the association at the receiving endpoint before use.
        key=sha(pack([d['state'],d['lane'],o['text'],d['answer'],d['relations'],version,m['head'],m['digest']]))
        return dict(d,media_status='checked',media=m,link=key)
def main():
    deps,m=map(Path,sys.argv[1:3])
    digest=sys.argv[3]
    need(m.stat().st_size<=8388608)
    data=m.read_bytes()
    need(sha(data)==digest)
    with open_image(deps.resolve(),data) as cell:
        f=Speaker(cell)
        for _ in range(8192):
            line=sys.stdin.buffer.readline(1048577)
            if not line:break
            result=f.dispatch(line)
            print(pack(result).decode(),flush=True)
            if len(line)>1048576:break
if __name__=='__main__':main()
