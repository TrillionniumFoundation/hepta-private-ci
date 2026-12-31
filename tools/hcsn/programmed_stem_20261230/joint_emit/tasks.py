"""Cold-use the recovered byte kernels and compile only the six pinned pure HIA functions."""
from pathlib import Path
import argparse,json,re,sys,tempfile,types
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from consume import digest,check,Emitter,prepare,native,np
import arithmetic,kernels
FIELDS=json.loads((D/'FIELDS.json').read_bytes())
CLOCK=json.loads((D.parent/'joint_books/RESULTS.json').read_bytes())['control']

def physical(path,tag,pin):
    data=path.read_bytes()
    check(digest(data)==pin['matrix'],'physical')
    a=np.frombuffer(data,'<f4').reshape(2560,2560)
    obj=kernels.load('10')
    obj[1].fill(0)
    calls=[]
    def supply(_,shape):
        check(shape==a.shape,'tensor')
        calls.append(1)
        return a
    f=arithmetic.project
    independent=types.FunctionType(f.__code__,dict(f.__globals__,tensor=supply))
    matrix,y=independent(obj,None,tag)
    seen=(y>0).astype('u1').tobytes()
    check(matrix is a and calls==[1] and digest(seen)==pin['page'],'physical projection')
    return seen

def reader(folder,version,full=False):
    check(version in (5,6) and (version==6 or not full),'edition')
    rec=FIELDS['versions'][version-5]
    if full:
        a,b=((folder/(str(k)+'.dense')).read_bytes() for k in (34,37))
    else:
        a=physical(folder/'34.f32',34,CLOCK)
        b=physical(folder/(str(version)+'.f32'),37,rec)
    pins={'34':CLOCK['page'],'37':rec['page'],'weight':rec['weight']}
    return Emitter(a,b,pins)

class Session:
    def __init__(self,src,functions):
        self.functions=functions
        self.route={k.lstrip(b'\0').decode('utf-8'):src.role(k.lstrip(b'\0').decode('utf-8')) for k in src.dictionary}
    @staticmethod
    def number(token):
        check(re.fullmatch('[0-9]{1,3}',token) and int(token)<256,'range')
        return int(token)
    def answer(self,line):
        check(isinstance(line,str) and len(line)<=120,'input')
        pieces=[s.strip() for s in line.split('|')]
        check(2<=len(pieces)<=4,'length')
        value=self.number(pieces[0])
        for part in pieces[1:]:
            words=part.split()
            check(len(words)==2,'clause')
            name,num=words
            i=self.route.get(name.lower())
            check(i in self.functions,'role')
            value=self.functions[i](value,self.number(num))
        return value

if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('work',type=Path)
    arg.add_argument('folder',type=Path)
    arg.add_argument('query')
    arg.add_argument('--dense',action='store_true')
    arg.add_argument('--version',type=int,default=6,choices=(5,6))
    q=arg.parse_args()
    r=reader(q.folder,q.version,q.dense)
    with tempfile.TemporaryDirectory() as t:
        funcs,proof=native(q.work,Path(t),r)
        print(Session(r,funcs).answer(q.query))
