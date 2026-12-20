"""Rebuild real affine, writer, drift, finite-volume and Erlang law from a verified frozen fixture."""
import ast,base64,json
from intervals import *
def decode(meta):
    # Parse the constants as data, never execute the job payload.
    import verify
    tree=ast.parse((verify.root/'payload.py').read_bytes())
    value,=[z.value for z in tree.body if isinstance(z,ast.Assign) and isinstance(z.targets[0],ast.Name) and z.targets[0].id=='FROZEN']
    archive=base64.b64decode(ast.literal_eval(value),validate=True)
    assert verify.sha(archive)=='0a4e9410af0d083d3ccd6349123386c3a3bfadaee7247a6b5f02591221d6ba59'
    db=verify.members(archive,lambda p:p.parts[0] not in ('outputs','shape_result.json'))
    record=json.loads(db['source/codex-rs/hepta-neuron/tests/fixtures/hcsn-streaming-ridge-v1.json'])
    data=bytes.fromhex(record['state_hex'])
    assert verify.sha(data)==record['state_digest']
    tag=b'hepta.hcsn.complete-research-state.v2\0'
    fields=('request_digest','base_checkpoint_digest','code_digest','dataset_digest','runtime_digest',
            'backend_state_schema_digest','parameter_mask_digest','learning_rule_digest')
    prefix=tag+b''.join(bytes.fromhex(record['binding'][f]) for f in fields)+b'\0'
    assert data.startswith(prefix)
    p=len(prefix)
    sections={}
    for field in ('parameters','backend','optimizer','controller','rng','cost_ledger','history'):
        n=int.from_bytes(data[p:p+8],'big')
        p+=8
        assert 0<=n<=len(data)-p
        sections[field]=data[p:p+n]
        p+=n
    assert p==len(data) and not sections['optimizer']
    params=json.loads(sections['parameters'])
    assert verify.sha(json.dumps(params,sort_keys=True).encode())==meta['parameters_sha256']
    assert meta['configuration']==json.loads(sections['backend'])['config']
    def unpack(t):
        u=np.array(t['bits'],dtype='<u8').view('<f8').reshape(t['shape'])
        assert np.isfinite(u).all()
        return arr(u)
    return {k:unpack(t) for k,t in params['flow'].items()}

def relu(x):return I(max(x.lo,0),max(x.hi,0))
def front(raw,c,p,initial):
    inputs=arr(raw[:,:2])
    aff=lambda name:inputs@p[name+'.weight'].T+p[name+'.bias']
    drive=aff('drive')
    writer=aff('writer')
    def exact_tanh(x):
        assert x.lo==x.hi
        return tanh_float(Q(x.lo,S))
    drifts=[point(c['base_drift'])+point(c['drift_scale'])*exact_tanh(x) for x in drive.flat]
    marks=[[exact_tanh(x) for x in row] for row in writer]
    width=val(Q(1,2))
    D=point(c['sigma'])*point(c['sigma'])/(point(2)*width*width)
    rate=point(2)/point(c['refractory'])
    def make(i,dt):
        drift=drifts[i]
        right=relu(drift)/width+D
        left=relu(-drift)/width+D
        B=empty(6,6)
        for j in range(4):
            l=left+(D if j==0 else Z)
            r=right+(D if j==3 else Z)
            B[j,j-1 if j else 4]=l
            B[j,j+1 if j!=3 else 5]=r
            B[j,j]=-(l+r)
        G=empty(7,7)
        G[:4,:5]=B[:4,:5]
        G[:4,6]=B[:4,5]
        G[4,4]=-rate
        G[4,5]=rate
        G[5,5]=-rate
        G[5,:4]=initial[0,:4]*rate
        assert all(x.lo<=0<=x.hi for x in G.sum(1))
        A=empty(9,9)
        A[:7,:7]=G
        A[:4,7]=B[:4,4]
        A[:4,8]=U
        return A*dt,B*dt,G,A[:7,7],marks[i]
    return make,dict(writer_raw=writer,drive_raw=drive,drift=np.array(drifts).reshape(264,1))

