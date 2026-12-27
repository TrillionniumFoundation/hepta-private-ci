"""Read the arithmetic declarations in pinned build files. No source is executed."""
import ast
from dataclasses import dataclass
import operator
import numpy as np
from data import check

@dataclass
class Network:
    W:list
    b:list
    act:str

    @property
    def shape(self):
        return (self.W[0].shape[1],*(len(b) for b in self.b))

    def clone(self):
        return Network([v.copy() for v in self.W],[v.copy() for v in self.b],self.act)

    def validate(self):
        check(self.act in ('relu','sigmoid','tanh') and len(self.W)==len(self.b),'network')
        check(1<=len(self.W)<=3 and self.shape[-1]==2,'layers')
        for i,(w,b) in enumerate(zip(self.W,self.b)):
            check(w.shape==(len(b),self.shape[i]) and b.shape==(len(b),) and 0<len(b)<=64
                  and np.isfinite(w).all() and np.isfinite(b).all(),'dimensions or numeric')
        return self

    def states(self,x):
        z=[x]
        for i,(w,b) in enumerate(zip(self.W,self.b)):
            h=z[-1]@w.T+b
            if i==len(self.b)-1:
                z.append(h)
            elif self.act=='relu':
                z.append(np.maximum(h,0))
            elif self.act=='tanh':
                z.append(np.tanh(h))
            elif self.act=='sigmoid':
                z.append(1./(1+np.exp(-np.clip(h,-60,60))))
            else:
                raise ValueError('activation')
        return z

    def logits(self,x):
        return self.states(x)[-1]

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.USub:operator.neg,ast.UAdd:operator.pos,ast.Not:operator.not_,
     ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.IsNot:operator.is_not,ast.Gt:operator.gt,
     ast.Lt:operator.lt,ast.LtE:operator.le,ast.NotIn:lambda x,y:x not in y}
ALLOWED=set(('Module Constant Name Load Store Attribute Subscript Assign Expr Tuple UnaryOp BinOp '
             'Call keyword List Import alias arg Dict For FunctionDef arguments Slice JoinedStr '
             'FormattedValue AugAssign Compare comprehension IfExp If Return DictComp ListComp '
             'SetComp Global Lambda GeneratorExp Assert BoolOp And').split())
ALLOWED.update(o.__name__ for o in OPS)
ATTRS={'describe','W','b','hinge','feat','Net','save','per_raw','z','items','array','zeros',
       'spec','raw','append','N_IN','log','index'}

def syntax(src):
    check(len(src)<32768,'size')
    tree=ast.parse(src)
    check(sum(1 for _ in ast.walk(tree))<=5000,'syntax budget')
    for node in ast.walk(tree):
        check(type(node).__name__ in ALLOWED,type(node).__name__)
        if isinstance(node,ast.Import):
            check(ast.unparse(node) in ('import lib','import numpy as np'),'unrecognized module')
        if isinstance(node,ast.Attribute):
            check(node.attr in ATTRS,'attribute')
        if isinstance(node,ast.Name):
            check('__' not in node.id,'identifier')
        if isinstance(node,ast.Constant):
            check(type(node.value) in (float,int,str,bool,type(None)),'literal')
        if isinstance(node,(ast.Lambda,ast.FunctionDef)):
            a=node.args
            check(not (a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or
                       getattr(node,'decorator_list',[])),'helper signature')
    return tree

class Ret(Exception):
    pass

@dataclass
class Helper:
    node:object
    defaults:dict

class Declarations:
    """Finite arithmetic and assignments for inspected files, not a security sandbox."""
    def __init__(self,features):
        self.features=features
        self.names=[f['name'] for f in features]
        self.root={}
        self.env=self.root
        self.globals=set()
        self.count=0
        self.saved=None
        self.net=None
        self.depth=0

    def budget(self):
        self.count+=1
        check(self.count<100000,'step budget')

    def assign(self,lhs,value):
        if isinstance(lhs,ast.Name):
            (self.root if lhs.id in self.globals else self.env)[lhs.id]=value
        elif isinstance(lhs,ast.Tuple):
            for node,val in zip(lhs.elts,value,strict=True):
                self.assign(node,val)
        elif isinstance(lhs,ast.Subscript):
            arr=self.read(lhs.value)
            check(type(arr) in (np.ndarray,dict,list),'array')
            arr[self.read(lhs.slice)]=value
        else:
            raise ValueError('assignment')

    def helper(self,n):
        params=[a.arg for a in n.args.args]
        vals=[self.read(e) for e in n.args.defaults]
        return Helper(n,dict(zip(reversed(params),reversed(vals))))

    def invoke(self,f,args,kw):
        node=f.node
        params=[a.arg for a in node.args.args]
        bound=dict(zip(params,args))
        check(len(args)==len(bound) and not set(bound)&set(kw),'binding')
        loc=f.defaults|bound|kw
        check(set(loc)==set(params) and self.depth<8,'arguments')
        old,g=self.env,self.globals
        self.env,self.globals=loc,set()
        self.depth+=1
        try:
            if isinstance(node,ast.Lambda):
                return self.read(node.body)
            self.block(node.body)
        except Ret as r:
            return r.args[0]
        finally:
            self.depth-=1
            self.env,self.globals=old,g

    def block(self,commands):
        for node in commands:
            self.budget()
            if isinstance(node,ast.Import):
                continue
            if isinstance(node,ast.FunctionDef):
                self.env[node.name]=self.helper(node)
            elif isinstance(node,ast.Assign):
                v=self.read(node.value)
                for lhs in node.targets:
                    self.assign(lhs,v)
            elif isinstance(node,ast.AugAssign):
                x,y=self.read(node.target),self.read(node.value)
                if isinstance(x,np.ndarray):
                    np.copyto(x,OPS[type(node.op)](x,y))
                else:
                    self.assign(node.target,OPS[type(node.op)](x,y))
            elif isinstance(node,ast.Expr):
                self.read(node.value)
            elif isinstance(node,ast.Global):
                self.globals.update(node.names)
            elif isinstance(node,ast.If):
                self.block(node.body if self.read(node.test) else node.orelse)
            elif isinstance(node,ast.For):
                check(not node.orelse,'loop')
                for v in self.read(node.iter):
                    self.budget()
                    self.assign(node.target,v)
                    self.block(node.body)
            elif isinstance(node,ast.Return):
                raise Ret(self.read(node.value))
            elif isinstance(node,ast.Assert):
                check(self.read(node.test),'assertion in declarations')
            else:
                raise ValueError(type(node).__name__)

    def comp(self,n):
        old=self.env
        self.env=old.copy()
        values=[]
        def visit(gs):
            self.budget()
            if not gs:
                values.append((self.read(n.key),self.read(n.value)) if
                              isinstance(n,ast.DictComp) else self.read(n.elt))
                return
            for x in self.read(gs[0].iter):
                self.budget()
                self.assign(gs[0].target,x)
                if all(self.read(cond) for cond in gs[0].ifs):
                    visit(gs[1:])
        visit(n.generators)
        self.env=old
        return (dict(values) if isinstance(n,ast.DictComp) else
                set(values) if isinstance(n,ast.SetComp) else values)

    def num(self,key):
        f=self.features[self.names.index(key)]
        check(f['kind']=='numeric','raw unit on category')
        return f

    def create(self,widths,act):
        dims=[len(self.names),*widths,2]
        check(self.net is None and len(dims)<=4 and all(type(i)==int and 0<i<=64 for i in dims),'width')
        self.net=Network([np.zeros((b,a)) for a,b in zip(dims,dims[1:])],
                         [np.zeros(k) for k in dims[1:]],act).validate()
        return self.net

    def hinge(self,net,layer,i,key,raw,scale=1.,above=True):
        check(net is self.net and layer==0,'hinge')
        f=self.num(key)
        t=(raw-f['mean'])/f['std']
        s=scale if above else -scale
        net.W[0][i,self.names.index(key)]=s
        net.b[0][i]=-s*t

    def call(self,n):
        args=[self.read(x) for x in n.args]
        kw={k.arg:self.read(k.value) for k in n.keywords}
        op=ast.unparse(n.func)
        if op=='lib.Net':
            return self.create(*args,**kw)
        if op=='lib.hinge':
            return self.hinge(*args,**kw)
        if op in ('net.describe','print'):
            return None
        if op=='net.save':
            check(not args and not kw and self.saved is None,'save')
            self.saved=self.net.clone().validate()
            return None
        if op=='lib.feat':
            return self.names.index(*args)
        if op=='lib.per_raw':
            return self.num(args[0])['std']*args[1]
        if op=='lib.z':
            f=self.num(args[0])
            return (args[1]-f['mean'])/f['std']
        if op=='lib.raw':
            f=self.num(args[0])
            return args[1]*f['std']+f['mean']
        if op=='np.zeros':
            sizes=args[0] if type(args[0])==tuple else (args[0],)
            check(1<=len(sizes)<=2 and all(type(x)==int and 0<=x<=64 for x in sizes),'zeros')
            return np.zeros(args[0])
        if op=='np.array':
            v=np.asarray(args[0])
            check(v.size<=4096 and v.dtype.kind in 'ifu','numeric small array')
            return v
        if op=='np.log':
            return np.log(args[0])
        if op=='range':
            r=range(*args)
            check(len(r)<=128,'range')
            return r
        if op in ('len','list','abs','sorted','enumerate'):
            return {'len':len,'list':list,'abs':abs,'sorted':sorted,'enumerate':enumerate}[op](*args)
        if isinstance(n.func,ast.Attribute):
            obj=self.read(n.func.value)
            kind=n.func.attr
            if type(obj)==list and kind=='append':
                return obj.append(*args)
            if type(obj)==list and kind=='index':
                return obj.index(*args)
            if type(obj)==dict and kind=='items':
                return obj.items()
            raise ValueError('unknown object operation')
        check(isinstance(n.func,ast.Name),'indirect call')
        v=self.read(n.func)
        if v is self.names:
            return self.names.index(*args)
        check(type(v) is Helper,'unknown function')
        return self.invoke(v,args,kw)

    def read(self,n):
        self.budget()
        r=self.read
        if n is None:
            return None
        if isinstance(n,ast.Constant):
            return n.value
        if isinstance(n,ast.Name):
            check(n.id in self.env or n.id in self.root,'missing name '+n.id)
            return self.env.get(n.id,self.root.get(n.id))
        if isinstance(n,ast.Attribute):
            key=ast.unparse(n)
            if key=='net.W':
                return self.net.W
            if key=='net.b':
                return self.net.b
            if key=='lib.feat':
                return self.names
            if key=='lib.spec':
                return {'features':self.features}
            if key=='lib.N_IN':
                return len(self.names)
            raise ValueError('unknown attribute')
        if isinstance(n,ast.Call):
            return self.call(n)
        if isinstance(n,ast.Dict):
            items={}
            for k,v in zip(n.keys,n.values):
                if k is None:
                    sub=r(v)
                    check(type(sub)==dict,'mapping expansion')
                    items.update(sub)
                else:
                    items[r(k)]=r(v)
            return items
        if isinstance(n,(ast.List,ast.Tuple)):
            return (list if isinstance(n,ast.List) else tuple)(r(i) for i in n.elts)
        if isinstance(n,(ast.ListComp,ast.DictComp,ast.SetComp,ast.GeneratorExp)):
            return self.comp(n)
        if isinstance(n,ast.BinOp):
            a,b=r(n.left),r(n.right)
            if isinstance(n.op,ast.Mult):
                for x in (a,b):
                    check(not isinstance(x,(str,tuple,list)),'repetition')
            return OPS[type(n.op)](a,b)
        if isinstance(n,ast.UnaryOp):
            return OPS[type(n.op)](r(n.operand))
        if isinstance(n,ast.Compare):
            check(len(n.ops)==1,'comparison')
            return OPS[type(n.ops[0])](r(n.left),r(n.comparators[0]))
        if isinstance(n,ast.BoolOp):
            return all(r(v) for v in n.values)
        if isinstance(n,ast.IfExp):
            return r(n.body if r(n.test) else n.orelse)
        if isinstance(n,ast.Slice):
            return slice(r(n.lower),r(n.upper),r(n.step))
        if isinstance(n,ast.Subscript):
            return r(n.value)[r(n.slice)]
        if isinstance(n,ast.Lambda):
            return self.helper(n)
        if isinstance(n,ast.JoinedStr):
            return ''.join(str(r(x)) for x in n.values)
        if isinstance(n,ast.FormattedValue):
            return str(r(n.value))
        raise ValueError(type(n).__name__)

    def reconstruct(self,src):
        self.block(syntax(src).body)
        check(self.saved is not None,'missing network')
        return self.saved

if __name__=='__main__':
    import data
    data.chain()
    n=0
    for task in data.TARGET:
        for blind in (False,True):
            d,y,_=data.rows(task,blind)
            for i in range(5):
                _,f=data.encode(d,data.split(y,i)[0])
                try:
                    net=Declarations(f).reconstruct(data.source(task,blind,i).read_text())
                    n+=1
                except Exception as e:
                    print(task,blind,i,repr(e))
    print(n,'models')
