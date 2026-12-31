"""Host array control and the HIA checked cell kernel. Restrict input arrays to a pinned bank."""
from flow_replay import *
from hcsn.leased_stem_20261230 import hia_kernel as kernel
import ctypes as ct,subprocess,time
def build(d,hia):
    asm,native,_=kernel._compiler(hia)
    p=d/'flow_pair.hepta';source=p.read_text()
    g=asm.assemble_program(source,source_name=p.name)
    lib=d/'flow_mac.so'
    receipt=native.build_program_machine(g.as_dict(),lib)
    need(receipt['ok']and receipt['artifact_sha256']==sha(lib.read_bytes()),'hia')
    shim=d/'flow_host.so'
    subprocess.run(['cc','-std=c11','-O3','-fPIC','-shared','-Wall','-Wextra','-Werror',
        d/'flow_pair.c','-o',shim],check=True)
    reads=ct.CDLL(str(lib));host=ct.CDLL(str(shim))
    for call in [host.single,host.compiled,host.paired]:
        call.argtypes=[ct.c_void_p]*3+[ct.c_size_t]*3+[ct.c_void_p]*3
        call.restype=ct.c_int
    return reads,host,dict(hia={k:receipt[k]for k in ('target','artifact_sha256','implementation_sha256',
        'machine_text_sha256','machine_text_bytes')},shim=sha(shim.read_bytes()),
        cc=subprocess.check_output(['cc','-dumpfullversion'],text=True).strip())
def attempt(reads,op,w,initial,plan,trail):
    work=initial.copy()
    count=len(work)
    out=np.zeros(count,dtype='<u4')
    carry=ct.c_uint64(Q//2)
    hashes=[];start=time.perf_counter_ns()
    for j,p in enumerate(plan):
        i=j*count//6;k=i+count//6
        code=op(work.ctypes.data,w[p].ctypes.data,out.ctypes.data,count,i,k,reads.cell_pair,reads.flow_mac,ct.byref(carry))
        need(code==0,'host')
        if trail:hashes.append(sha(carry.value.to_bytes(8,'little')+work[k:].tobytes()))
    elapsed=time.perf_counter_ns()-start
    values=(out.astype('i8').reshape(6,-1).sum(1)).cumsum().tolist()
    return elapsed,values,hashes
def run(d,bank,hia,ref,lock):
    raw=ref.read_bytes()
    need(sha(raw)==lock,'lock')
    record=json.loads(raw)
    reads,host,buildinfo=build(d,hia)
    entries=[]
    for n in (32,64,128,256,512):
        section=record['cases'][str(n)]
        f=bank/('balanced'+str(n)+'.npy')
        need(sha(f.read_bytes())==section['weights'],'bank')
        full=np.load(f,allow_pickle=False)
        w=np.ascontiguousarray(full[4:,:,:2],dtype='<u4')
        need(w.shape==(3,int(n*T),2) and np.all(w.sum((1,2))<=Q)and not w[:,0].any(),'size')
        tests=section['tests']
        ticks=[[],[],[]]
        for name,mix in PROFILES:
            init=seed(full[:4,:,:2].astype('<u8',order='C'),mix)
            need(init.flags.c_contiguous and int(init.sum())<=Q**2,'seed')
            for mode,plan in SCHEDULES:
                row=next(r for r in tests if r['name']==name+'-'+mode)
                for repeat in range(7):
                    for j in [(repeat+l)%3 for l in range(3)]:
                        op=[host.single,host.compiled,host.paired][j]
                        elapsed,values,hashes=attempt(reads,op,w,init,plan,repeat==0)
                        need(values==row['final']and (repeat!=0 or hashes==row['states']),'checkpoints')
                        if repeat:ticks[j].append(elapsed)
        med=[int(np.median(x))for x in ticks]
        size=int(n*T)
        entries.append(dict(n=n,length=size,per_flow_mac=size*(size-1),ticks=ticks,median_ns=med,
            checked_panels=12,hashes_per_panel=6))
        print(n,med,flush=True)
    save(d,'flow_pair.json',dict(build=buildinfo,source=lock,results=entries))
