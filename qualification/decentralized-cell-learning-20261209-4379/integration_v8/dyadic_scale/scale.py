"""Fixed-width full-state comparison on 32 synthetic HCSN episodes. Single CPU process."""
from pathlib import Path
import json,sys,hashlib,struct,time,tempfile
import cases
sha=lambda b:hashlib.sha256(b).hexdigest()
MODES=['native','column','singleton','hybrid']
WIDTHS=(1,2,4,8,16,32)
ORDERS=('asc','desc')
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
    assert data.shape==(32,8,4) and cfg.bins==4 and cfg.content_size==2
    y=data[:,:,3].contiguous().numpy().reshape(256,1)
    dt=xdata['ticks_us']
    assert len(dt)==8 and max(dt)==100000
    def col18(A):
        e=A.new_zeros((len(A),6))
        e[:,4]=1
        v=e
        for k in range(18,0,-1):
            z=A[:,:,0]*v[:,0,None]
            for j in range(1,6):z=z+A[:,:,j]*v[:,j,None]
            v=e+z/k
        return v[:,:4]
    class Observed(env['BatchedFlow']):
        def _remap(self,state,boundary):
            before=super()._remap(state,boundary)
            self.info['remap']=before[0]
            self.info['jump']=before[2]
            return before
        def _transport(self,written,generator,event,spatial,duration):
            # Call the original method on untouched arguments. This is diagnostic, not timing code.
            density,inc,h=super()._transport(written,generator,event,spatial,duration)
            b,d=event.shape
            active=torch.cat((written.new_ones(4),written.new_zeros(3)))
            weights=torch.stack((event,active.expand_as(event)),-1)
            aug=torch.cat((torch.cat((generator,weights),-1),written.new_zeros(b,2,d+2)),-2)*duration
            action=torch.matrix_exp(aug)
            assert torch.equal(density,written@action[:,:d,:d])
            assert torch.equal(inc,written@action[:,:d,d:])
            if self.mode=='hybrid':
                action=torch.cat([torch.matrix_exp(part.contiguous().clone()) for part in aug.split(1)])
                density=written@action[:,:d,:d]
                inc=written@action[:,:d,d:]
            A=spatial*duration
            if self.mode in ('column','hybrid'):h=col18(A)
            self.info.update(written=written,augmented=aug,action=action,spatial=A,increments=inc,hit=h)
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
            if mode=='hybrid':
                def singleton(x,mod=layer):
                    return torch.cat([F.linear(xx.contiguous().clone(),mod.weight,mod.bias) for xx in x.split(1)])
                layer.forward=singleton
            def record(module,args,result,key=label):
                m.info[key]=result
            layer.register_forward_hook(record)
        return m
    def groups(width,order,mode):
        indices=list(range(32))
        if order=='desc':indices.reverse()
        for off in range(0,32,width):
            ids=indices[off:off+width]
            if mode=='singleton':
                for ep in ids:yield [ep]
            else:yield ids
    def forward(model,groups):
        values={}
        seen=np.zeros(256,dtype=np.int8)
        for ids in groups:
            state=model.initial_state(len(ids),like=data)
            clock=0
            for tick,micros in enumerate(dt):
                z=data[ids,tick,:].clone()
                model.info={}
                features,state,diagnostics=model.step(z[:,:2].contiguous(),state,dt=micros/1_000_000,
                                                       boundary_override=z[:,2].contiguous())
                clock+=micros
                assert state.time_micros==clock and state.config==cfg
                ix=[ep*8+tick for ep in ids]
                seen[ix]+=1
                model.info.update(features=features,density=state.density,boundary=state.boundary,
                                  drift=diagnostics['drift'],clock=z.new_full((len(ids),),clock),
                                  writer_mark=model.info['writer_raw'].tanh())
                for key,tensor in model.info.items():
                    rows=tensor.detach().cpu().contiguous().numpy().reshape(len(ids),-1)
                    if key not in values:values[key]=np.empty((256,rows.shape[1]),dtype='<f8')
                    values[key][ix]=rows
        assert (seen==1).all()
        assert max(np.linalg.norm(A,ord=np.inf) for A in values['spatial'].reshape(-1,6,6))<1
        assert values['density'].shape==(256,21)
        assert np.array_equal(values['clock'].reshape(32,8),np.tile(np.cumsum(dt),(32,1)))
        return values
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
        for ids in groups:
            for tick in range(8):
                ix=[ep*8+tick for ep in ids]
                packed[ix]=infer(x[ix]).numpy()
        tensors=dict(gram=G.numpy(),cross=C.numpy(),parameters=params.reshape(1,8).numpy(),
                     predictions=canonical,batch_predictions=packed)
        return tensors,dict(exact_sha256=sha(json.dumps(prop['exact'],separators=(',',':')).encode()),
                    numerical_checks=True,active_readout_unchanged=True,solves=prop['proposal_calls'],train_rows=n,
                    holdout_rows=256-n,train_mse=float(np.mean((canonical[:n]-y[:n])**2)),
                    holdout_mse=None if n==256 else float(np.mean((canonical[n:]-y[n:])**2)))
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
    schedule=[(mode,w,s) for mode in MODES for w in WIDTHS for s in ORDERS]
    tracks=[]
    with torch.no_grad(),tempfile.TemporaryDirectory(prefix='ridge-scale-') as scratch:
        for mode in MODES:
            model=create(mode)
            for method,w,s in schedule:
                if method!=mode:continue
                name=f'{mode}-{w}-{s}'
                begin=time.monotonic()
                parts=list(groups(w,s,mode))
                values=forward(model,parts)
                forward_seconds=time.monotonic()-begin
                fits={}
                for scope,n in [('full',256),('held',192)]:
                    solved,notes=fit(values['features'],n,name+'-'+scope,parts,Path(scratch))
                    values.update({scope+'_'+k:v for k,v in solved.items()})
                    fits[scope]=notes
                ids={k:encode(k,v) for k,v in sorted(values.items())}
                tracks.append(dict(name=name,partition_count=len(parts),references=ids,solvers=fits,
                                   diagnostics_seconds=forward_seconds,wall_seconds=time.monotonic()-begin))
            if time.monotonic()-started>475:raise TimeoutError('diagnostic task time bound')
    verify_sources(base)
    assert len(tracks)==48
    table=dict(schema='hepta-synthetic-scale-table-v1',runtime=env['runtime'],feature_names=model_names,
               configuration=frozen['backend']['config'],parameters_sha256=sha(json.dumps(frozen['parameters'],sort_keys=True).encode()),
               mode_order=MODES,widths=WIDTHS,orders=ORDERS,tracks=tracks,bank=bank,trace_bytes=len(payload),
               trace_sha256=sha(payload),input_sha256=sha(check_input),ridge=0.01,unpenalized_bias=True,
               episodes=32,ticks_per_episode=8,heldout_episodes=[24,25,26,27,28,29,30,31],wall_seconds=time.monotonic()-started,
               source_sha256=sha(Path(__file__).read_bytes()),cases_sha256=sha(Path(cases.__file__).read_bytes()),
               live_episodes=0,original_fixture_rows_used=0)
    (out/'TRACES.bin').write_bytes(payload)
    (out/'INPUTS.json').write_bytes(check_input)
    (out/'INDEX.json').write_text(json.dumps(table,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps({k:table[k] for k in ['runtime','trace_sha256','trace_bytes','wall_seconds','input_sha256']}))
if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
