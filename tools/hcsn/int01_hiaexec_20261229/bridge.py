"""Translation validation and a scalar v9 host around an unchanged internal function."""
import json
import sys
from pathlib import Path
from hashlib import sha256

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_hiaexec_20261229'
NAME='temporal_v2_step_be'
CORE='073c3bb8536f20c5288e2d64fcfd6df801e917d3e35cc499a619d825a3e62f48'
PROOF={'execute':'14a11f83e78e59e0bc2b667fba908cbd1b196c904ba42782382515f26e9fcd9d',
       'ssa':'b3ca26234cbbe2b9bfabf5113f39e821e3a4b1cd6a7f081afdd2b98898571287',
       'solver':'13d0a5353156e6aec299633779789a6824577883c9b40e506ded2892fc9e32a7'}


def exact(repo):
    proof=repo.resolve()/'tools/hcsn/int01_proof_20261229'
    for name,digest in PROOF.items():
        if sha256((proof/(name+'.py')).read_bytes()).hexdigest()!=digest:
            raise ValueError('stale proof '+name)
    sys.path.insert(0,str(proof))
    import execute,ssa,solver
    for mod in (execute,ssa,solver):
        ssa.need(Path(mod.__file__).resolve()==proof/(mod.__name__+'.py'),'module origin')
    return ssa,execute


def encode(doc):
    return json.dumps(doc,separators=(',',':'),sort_keys=True).encode()


def independent(p):
    def params(names):
        return [dict(name=k,type=p.types[k]) for k in names]
    blocks=[]
    for block,rows in p.code.items():
        cond,paths=p.edges[block]
        if paths[0][0] is None:
            term=dict(op='ret',values=paths[0][1])
        else:
            moves=[dict(target=q,args=args) for q,args in paths]
            if cond is None:
                term=dict(op='jump',**moves[0])
            else:
                term={'op':'branch','cond':cond,'then':moves[0],'else':moves[1]}
        instructions=[dict(op=i.op,args=list(i.args),attrs={} if i.imm is None else {'value':i.imm},
                           out=[] if i.dest=='_' else params([i.dest])) for i in rows]
        blocks.append(dict(id=block,params=params(p.args[block]),ops=instructions,term=term))
    fn=dict(name=NAME,params=params(p.args['entry']),returns=['u32'],effects=['read','write','trap'],
            entry='entry',blocks=blocks)
    return dict(schema='hepta.hia.program.v9',module='temporal_trace_v2',functions=[fn])


def host(full):
    # The caller uses individual bytes. None of its encoding depends on word endianness.
    params=([dict(name='x'+str(i),type='u8') for i in range(40)] if full else
            [dict(name=k,type='usize') for k in ('n','m')])
    ops=[]
    def op(name,typ,*args,**attrs):
        reg='k'+str(len(ops))
        ops.append(dict(op=name,args=list(args),attrs=attrs,
                        out=[dict(name=reg,type=typ)] if typ else []))
        return reg
    def index(i):
        return op('const','usize',value=i)
    a,b=(index(40),index(24)) if full else ('n','m')
    src,dst=op('buffer.new','buffer',a),op('buffer.new','buffer',b)
    if full:
        offsets=[index(i) for i in range(40)]
        init=op('borrow.mut','mutbuf',src)
        for i in range(40):
            op('buffer.store',None,init,offsets[i],params[i]['name'])
        op('loan.end',None,init)
    x,y=op('borrow.read','readbuf',src),op('borrow.mut','mutbuf',dst)
    op('buffer.fill',None,y,op('const','u8',value=165))
    ret=[op('call','u32',x,y,function=NAME)]
    if full:
        ret.extend(op('buffer.load','u8',buf,pos) for buf,n in ((x,40),(y,24)) for pos in offsets[:n])
    for k in (x,y):
        op('loan.end',None,k)
    for k in (src,dst):
        op('owner.drop',None,k)
    body=dict(id='start',params=params,ops=ops,term=dict(op='ret',values=ret))
    return dict(name='bytes_host' if full else 'length_host',params=params,entry='start',
                returns=['u32']+['u8']*(len(ret)-1),effects=['alloc','read','write','trap'],blocks=[body])


def tick_table(p,offset):
    counts={}
    for status in range(6):
        prefix=['entry','decode','drive','tau','elapsed']
        path=prefix[:status]+['bad'+str(status)] if status else prefix+['product']+['divide']*130+['roundout']
        ops=sum(len(p.code[k]) for k in path)
        counts[str(status)]=dict(operations=ops,blocks=len(path),core=ops+len(path)+1,
                                total=ops+len(path)+1+offset)
    return counts


class Validation:
    def __init__(self,repo,hroot):
        self.s,self.e=exact(repo)
        self.hroot=hroot.resolve()
        sys.path.insert(0,str(self.hroot))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import verify_program,HIAProgramRejected
        from hepta import hia_program_runtime as rt
        self.rt=rt
        self.verify=verify_program
        self.reject=HIAProgramRejected
        raw=self.s.load(repo)
        self.p=self.s.Program(raw)
        self.order={name:i for i,name in enumerate(self.p.code)}
        self.copy=independent(self.p)
        self.core=verify_program(assemble_program(raw.encode()))
        self.match(self.core)
        self.s.need(verify_program(encode(self.copy)).canonical_bytes==self.core.canonical_bytes,
                    'independent encoding rechecked')
        try:
            self.rt.execute_program(self.core,NAME,[0,0])
        except HIAProgramRejected as err:
            self.s.need(err.code=='E_HIA_INPUT' and not self.core.scalar_entrypoints,'scalar boundary')
            self.denied=err.code
        else:
            raise ValueError('unexpected admission')
        hosts=[host(True),host(False)]
        self.wrapper=verify_program(encode({**self.copy,'functions':self.copy['functions']+hosts}))
        whole=self.wrapper.as_dict()
        self.s.need(self.wrapper.scalar_entrypoints=={'bytes_host','length_host'},'only new scalar entries')
        self.s.need(encode({**whole,'functions':whole['functions'][:1]})==self.core.canonical_bytes,'kernel unchanged')
        self.s.need(encode(whole['functions'][1:])==encode(hosts),'host unchanged')
        self.offsets={q['name']:2+len(q['blocks'][0]['ops']) for q in hosts}
        self.ticks=tick_table(self.p,self.offsets['bytes_host'])
        self.len_ticks=self.ticks['1']['core']+self.offsets['length_host']
        self.ticks["1"]["total"]=self.len_ticks

    def match(self,official):
        self.s.need(encode(self.copy)==official.canonical_bytes and official.sha256==CORE,'canonical mismatch')

    def run(self,src,n=24,**limits):
        full=(len(src),n)==(40,24)
        self.s.need(isinstance(src,bytes) and 0<=len(src)<=40 and 0<=n<=40,'adapter extents')
        if not full:
            self.s.need(not any(src),'length host accepts zero-filled inputs')
        name='bytes_host' if full else 'length_host'
        args=list(src) if full else [len(src),n]
        cap=dict(max_steps=self.ticks['0']['total'] if full else self.len_ticks,
                 max_heap_bytes=len(src)+n,max_call_depth=2)
        return self.rt.execute_program(self.wrapper,name,args,**{**cap,**limits})

    def modules(self):
        modules={}
        for name,m in sorted(sys.modules.copy().items()):
            if name.startswith('hepta.') and hasattr(m,'__file__') and m.__file__:
                f=Path(m.__file__).resolve()
                self.s.need(f.parent==self.hroot/'hepta' and f.suffix=='.py','unexpected module origin')
                modules[f.name]=self.s.sha(f.read_bytes())
        return modules
