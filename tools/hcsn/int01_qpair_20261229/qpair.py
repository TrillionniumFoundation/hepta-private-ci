"""Pair the exact Q48 row writer and 12-slot native readout with unmodified HIA interpretation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct

READER='1a786c0b5d0ef755e0c9816c7fd26cb09c4d679159c5aac585ed3030623b527d'
WRITER='e814c3d5e288353ad0d92e8662b615b95643be33defc04fc2568274471d828bd'
Q=1<<48
SIGN=1<<64
SHIFT=1<<42
BASE=1<<24


def check(ok,name):
    if not ok:
        raise ValueError(name)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def assembly(prefix,nw,nh):
    """Use scalar words to create and release private buffers inside HIA."""
    check(nw in range(13) and nh in range(13),'shape')
    params=[dict(name=f'a{i}',type='u64') for i in range(nw+2*nh)]
    ops=[]
    def op(verb,ty,*args,**attrs):
        key=f'r{len(ops)}'
        ops.append(dict(op=verb,args=list(args),attrs=attrs,out=[dict(name=key,type=ty)] if ty else []))
        return key
    def index(i):
        return op('const','usize',value=i)
    src=[]
    position=0
    for count in (nw,2*nh):
        buf=op('buffer.new','buffer',index(count*8))
        dst=op('borrow.mut','mutbuf',buf)
        for i in range(count):
            op('buffer.store.u64.le',None,dst,index(8*i),params[position]['name'])
            position+=1
        op('loan.end',None,dst)
        src.append(buf)
    result=op('buffer.new','buffer',index(48))
    w,h=[op('borrow.read','readbuf',b) for b in src]
    y=op('borrow.mut','mutbuf',result)
    op('buffer.fill',None,y,op('const','u8',value=172))
    rc=op('call','u32',w,h,y,function='signed_mix')
    for k in (w,h,y):
        op('loan.end',None,k)
    view=op('borrow.read','readbuf',result)
    words=[op('buffer.load.u64.le','u64',view,index(8*i)) for i in range(6)]
    op('loan.end',None,view)
    for buf in [*src,result]:
        op('owner.drop',None,buf)
    return dict(name=prefix,params=params,entry='start',returns=['u32']+['u64']*6,
                effects=['alloc','read','write','trap'],blocks=[dict(id='start',params=params,ops=ops,
                term=dict(op='ret',values=[rc,*words]))])


def exact(w,h):
    if len(w)!=12 or len(h)!=12:
        return 1,None
    if min(w)<1 or max(w)>Q or min(h)<-SIGN or max(h)>SIGN:
        return 2,None
    if sum(w)!=Q:
        return 3,None
    total=sum(x*y for x,y in zip(w,h,strict=True))
    q,r=divmod(total,Q)
    rounded=q+int(r>Q//2 or (r==Q//2 and q%2))
    return 0,(total,rounded)


def pack_result(value):
    if value is None:
        return bytes([172])*48
    total,rounded=value
    u=total+Q*SIGN
    v=rounded+SIGN
    return struct.pack('<6Q',u%BASE,(u>>24)%BASE,(u>>48)%BASE,u>>72,v%BASE,v>>24)


class Coupled:
    def __init__(self,repo,folder,module=None):
        if module is None:
            import qhia as module
        from hepta.hia_program_runtime import execute_program
        from hepta.hia_program import verify_program
        from hepta.hia_agent_assembly import assemble_program
        self.native=module.HIA(repo,folder)
        self.winfo=self.native.winfo
        self.rinfo=self.native.rinfo
        self.stats=self.native.stats
        self.execute=execute_program
        self.verify=verify_program
        writer=(Path(repo)/'tools/hcsn/analytic_q42_20261229/edit.hepta').read_bytes()
        reader=module.specialize(Path(repo))
        check(sha256(writer).hexdigest()==WRITER and sha256(reader).hexdigest()==READER,'program source')
        self.writer=verify_program(assemble_program(writer))
        self.reader=verify_program(assemble_program(reader))
        check(self.reader.sha256==self.rinfo['core_sha256'] and self.writer.sha256==self.winfo['core_sha256'],
              'native and interpreter core')
        self.hosts={}
        self.counts=Counter()
        self.status=Counter()
        self.transcript=sha256()
        self.original=self.native.write
        self.native.write=self.write

    def host(self,nw,nh):
        key=(nw,nh)
        if key not in self.hosts:
            doc=self.reader.as_dict()
            wrap=assembly('row_host',nw,nh)
            compiled=self.verify(encode({**doc,'functions':doc['functions']+[wrap]}))
            whole=compiled.as_dict()
            check(encode({**whole,'functions':whole['functions'][:-1]})==self.reader.canonical_bytes
                  and whole['functions'][-1]==wrap and compiled.scalar_entrypoints=={'row_host'},
                  'unchanged reader and host')
            self.hosts[key]=compiled
        return self.hosts[key]

    def write(self,old,delta):
        got=self.original(old,delta)
        result=self.execute(self.writer,'edit_mass',[old,delta],max_steps=8,max_heap_bytes=0,max_call_depth=1)
        check(result['status']=='returned' and result['values']==[got] and got==old+delta-SHIFT,
              'writer divergence')
        self.counts['writes']+=1
        self.counts['write_ticks']+=result['steps']
        self.transcript.update(b'w'+struct.pack('>QQQ',old,delta,got))
        return got

    def move(self,prior,new):
        result=self.native.move(prior,new)
        check(result==new,'mass conservation')
        return result

    def raw(self,w,h):
        got=self.native.raw(w,h)
        args=list(w)
        for v in h:
            x=v+SIGN
            args.extend([x%SIGN,x>>64])
        program=self.host(len(w),len(h))
        result=self.execute(program,'row_host',args,max_steps=1200,max_heap_bytes=336,max_call_depth=2)
        res=result['resources']
        check(result['status']=='returned' and result['program_sha256']==program.sha256 and
              res['owners_created']==res['owners_dropped']==res['allocations']==res['frees']==3 and
              res['loans_started']==res['loans_ended']==6 and not any(res[k] for k in res if k.startswith('live_')),
              'read lifetime')
        code,*words=result['values']
        expected=exact(w,h)
        payload=struct.pack('<6Q',*words)
        check(got==expected and code==expected[0] and payload==pack_result(expected[1]),'reader divergence')
        self.counts['reads']+=1
        self.counts['read_ticks']+=result['steps']
        self.status[str(code)]+=1
        self.transcript.update(b'r'+bytes([len(w),len(h),code])+struct.pack('<'+'Q'*len(args),*args)+payload)
        return got

    def read(self,w,h):
        code,result=self.raw(w,h)
        check(code==0,'ineligible read')
        return result[1]

    def evidence(self):
        return dict(writer=self.writer.sha256,reader=self.reader.sha256,counts=dict(self.counts),
                    status=dict(self.status),transcript=self.transcript.hexdigest(),
                    hosts={f'{a}x{b}':v.sha256 for (a,b),v in sorted(self.hosts.items())},
                    native_write=self.winfo,native_read=self.rinfo)
