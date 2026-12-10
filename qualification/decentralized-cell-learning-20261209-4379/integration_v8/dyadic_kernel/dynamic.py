"""Interleaved-clock full-state comparison on 33 synthetic HCSN episodes. Single CPU process."""
from pathlib import Path
import json,sys,hashlib,struct,time,tempfile
import cases,kernels,subprocess
sha=lambda b:hashlib.sha256(b).hexdigest()
from cases import WIDTHS,MODES,plan
def run(base,out):
    started=time.monotonic()
    check_input=cases.blob()
    xdata=json.loads(check_input)
    sys.path.insert(0,str(base))
    from replay_repaired_backend import verify_sources,modules,frozen_base
    from replay_dyadic import active_head
    import canonical_dyadic as dy
    verify_sources(base)
    env=modules(base)
    torch=env['torch']
    np=env['np']
    assert sys.byteorder=='little' and torch.get_num_threads()==torch.get_num_interop_threads()==1
    fixture,frozen=frozen_base(base,env)
    F=torch.nn.functional
    cfg=env['FlowConfig'](**frozen['backend']['config'])
    data=torch.tensor(xdata['episodes'],dtype=torch.float64)
    assert data.shape==(33,8,4) and cfg.bins==4 and cfg.content_size==2
    y=data[:,:,3].contiguous().numpy().reshape(264,1)
    dt=xdata['ticks_us']
    assert len(dt)==33 and max(map(max,dt))==95000
    def col18(A):
        e=A.new_zeros((len(A),6))
        e[:,4]=1
        v=e
        for k in range(18,0,-1):
            z=A[:,:,0]*v[:,0,None]
            for j in range(1,6):z=z+A[:,:,j]*v[:,j,None]
            v=e+z/k
        return v[:,:4]
    try:
        poly,compiler=kernels.compile_c(base.parent)
        compiler['implementation']='restricted_C'
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError) as err:
        compiler=dict(implementation='restricted_numpy',reason=type(err).__name__)
        poly=kernels.vectorized
    class Observed(env['BatchedFlow']):
        def _transport(self,written,generator,event,spatial,duration):
            b,d=event.shape
            active=torch.cat((written.new_ones(4),written.new_zeros(3)))
            weights=torch.stack((event,active.expand_as(event)),-1)
            aug=torch.cat((torch.cat((generator,weights),-1),written.new_zeros(b,2,d+2)),-2)*duration
            A=spatial*duration
            if self.mode=='poly':
                result=poly(aug.contiguous().numpy(),written.contiguous().numpy())
                joined=torch.from_numpy(result)
                density=joined[:,:,:d].contiguous()
                inc=joined[:,:,d:].contiguous()
                h=col18(A)
            else:
                density,inc,h=super()._transport(written,generator,event,spatial,duration)
            self.info.update(written=written,augmented=aug,spatial=A,increments=inc,hit=h)
            return density,inc,h
    def create(mode):
        with torch.random.fork_rng(devices=[]):
            m=Observed(cfg)
        with torch.no_grad():
            for k,p in m.named_parameters():
                p.copy_(env['tensor_restore'](frozen['parameters']['flow'][k],p.shape))
        m.requires_grad_(False)
        m.mode=mode
        for label,layer in [('drive_raw',m.drive),('writer_raw',m.writer)]:
            def record(module,args,result,key=label):
                m.info[key]=result
            layer.register_forward_hook(record)
        return m
    def forward(model,schedule):
        values={}
        seen=np.zeros(264,dtype=np.int8)
        initial=model.initial_state(33,like=data)
        clocks=np.zeros(33,dtype=int)
        density=initial.density
        boundary=initial.boundary
        repeated=0
        changed=0
        for tick,parts in enumerate(schedule):
            next_d=torch.empty_like(density)
            next_b=torch.empty_like(boundary)
            for clock,micros,logical,ids in parts:
                assert (clocks[logical]==clock).all() and all(dt[j][tick]==micros for j in ids)
                n=len(logical)
                prev=type(initial)(density[ids].contiguous(),boundary[ids].contiguous(),clock,cfg)
                z=data[ids,tick,:].clone()
                model.info={}
                features,state,diag=model.step(z[:,:2].contiguous(),prev,dt=micros/1_000_000,
                                             boundary_override=z[:,2].contiguous())
                assert state.time_micros==clock+micros and state.config==cfg
                next_d[logical]=state.density[:n]
                next_b[logical]=state.boundary[:n]
                clocks[logical]+=micros
                ix=[i*8+tick for i in logical]
                seen[ix]+=1
                model.info.update(features=features,density=state.density,boundary=state.boundary,
                                  drift=diag['drift'],clock=z.new_full((len(ids),),clock+micros),
                                  physical_width=z.new_full((len(ids),),len(ids)))
                if n!=len(ids):
                    assert n==1 and len(ids)==2 and ids[0]==ids[1]
                    repeated+=1
                    changed+=int(any(v[0].contiguous().numpy().tobytes()!=v[1].contiguous().numpy().tobytes() for v in model.info.values()))
                for key,tensor in model.info.items():
                    rows=tensor.detach().cpu().contiguous().numpy().reshape(len(ids),-1)
                    if key not in values:values[key]=np.empty((264,rows.shape[1]),dtype='<f8')
                    values[key][ix]=rows[:n]
            density=next_d
            boundary=next_b
        assert (seen==1).all() and (clocks==400000).all()
        assert values['density'].shape==(264,21)
        assert np.array_equal(values['clock'].reshape(33,8),np.cumsum(np.array(dt),axis=1))
        assert max(np.linalg.norm(A,ord=np.inf) for A in values['spatial'].reshape(-1,6,6))<1
        return values,repeated,changed
    epoch=dict(digest=sha(check_input),ridge_bits_hex='3f847ae147ae147b')
    hx=lambda u:struct.pack('>d',float(u)).hex()
    def fit(X,n,tag,groups,folder):
        total=dy.ZERO
        for i in range(n):
            row=dict(features_bits_hex=[hx(t) for t in X[i]],targets_bits_hex=[hx(y[i,0])])
            total=dy.add_row(total,row)
        location=folder/tag
        location.mkdir()
        prop=dy.solve(env,epoch,location,tag,list(range(n)),total,active_head(env,frozen))
        assert prop['proposal_calls']==1 and prop['active_readout_unchanged']
        G,C=dy.rounded(env,total)
        c=prop['candidate']
        v=[struct.unpack('>d',bytes.fromhex(h))[0] for h in c['weights_bits_hex'][0]+c['bias_bits_hex']]
        params=torch.tensor(v,dtype=torch.float64)
        x=torch.from_numpy(X)
        def infer(t):return F.linear(t,params[:7].reshape(1,7),params[7:])
        canonical=infer(x).numpy()
        packed=np.empty_like(canonical)
        for tick,segments in enumerate(groups):
            for _,_,logical,ids in segments:
                ix=[ep*8+tick for ep in ids]
                packed[ix[:len(logical)]]=infer(x[ix]).numpy()[:len(logical)]
        tensors=dict(gram=G.numpy(),cross=C.numpy(),parameters=params.reshape(1,8).numpy(),
                     predictions=canonical,batch_predictions=packed)
        return tensors,dict(exact_sha256=sha(json.dumps(prop['exact'],separators=(',',':')).encode()),
                    numerical_checks=True,active_readout_unchanged=True,solves=prop['proposal_calls'],train_rows=n,
                    holdout_rows=264-n,train_mse=float(np.mean((canonical[:n]-y[:n])**2)),
                    holdout_mse=None if n==264 else float(np.mean((canonical[n:]-y[n:])**2)))
    model_names=list(create('native').feature_names)
    out.mkdir()
    payload=bytearray()
    bank={}
    anchors={}
    def encode(k,arr):
        a=np.ascontiguousarray(arr,dtype='<f8')
        assert np.isfinite(a).all()
        raw=a.tobytes()
        digest=sha(raw)
        if k not in bank:
            bank[k]={}
            anchors[k]=(digest,a.copy())
        ref,first=anchors[k]
        assert first.shape==a.shape
        if digest not in bank[k]:
            blob=raw if ref==digest else np.bitwise_xor(first.view('<u8'),a.view('<u8')).tobytes()
            bank[k][digest]=dict(offset=len(payload),size=len(blob),shape=list(a.shape),xor_base=ref if digest!=ref else None)
            payload.extend(blob)
        return digest
    schedule=[(mode,w) for mode in MODES for w in WIDTHS]
    tracks=[]
    with torch.no_grad(),tempfile.TemporaryDirectory(prefix='ridge-scale-') as scratch:
        for mode in MODES:
            model=create(mode)
            for method,w in schedule:
                if method!=mode:continue
                name=f'{mode}-{w}'
                begin=time.monotonic()
                parts=plan(dt,mode,w)
                values,duplicates,unequal=forward(model,parts)
                forward_seconds=time.monotonic()-begin
                fits={}
                for scope,n in [('full',264),('held',200)]:
                    solved,notes=fit(values['features'],n,name+'-'+scope,parts,Path(scratch))
                    values.update({scope+'_'+k:v for k,v in solved.items()})
                    fits[scope]=notes
                ids={k:encode(k,v) for k,v in sorted(values.items())}
                tracks.append(dict(name=name,partition_count=sum(map(len,parts)),scheduled_duplicates=duplicates,changed_copies=unequal,references=ids,solvers=fits,
                                   diagnostics_seconds=forward_seconds,wall_seconds=time.monotonic()-begin))
            if time.monotonic()-started>475:raise TimeoutError('diagnostic task time bound')
    verify_sources(base)
    assert len(tracks)==32
    table=dict(schema='hepta-dynamic-cross-clock-v1',runtime=env['runtime'],feature_names=model_names,
               configuration=frozen['backend']['config'],parameters_sha256=sha(json.dumps(frozen['parameters'],sort_keys=True).encode()),
               mode_order=MODES,layouts=WIDTHS,compiler=compiler,tracks=tracks,bank=bank,trace_bytes=len(payload),
               trace_sha256=sha(payload),input_sha256=sha(check_input),ridge=0.01,unpenalized_bias=True,
               episodes=33,ticks_per_episode=8,heldout_episodes=[25,26,27,28,29,30,31,32],wall_seconds=time.monotonic()-started,
               source_sha256=sha(Path(__file__).read_bytes()),cases_sha256=sha(Path(cases.__file__).read_bytes()),
               live_episodes=0,original_fixture_rows_used=0)
    (out/'TRACES.bin').write_bytes(payload)
    (out/'INPUTS.json').write_bytes(check_input)
    (out/'INDEX.json').write_text(json.dumps(table,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps({k:table[k] for k in ['runtime','trace_sha256','trace_bytes','wall_seconds','input_sha256']}))
if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
