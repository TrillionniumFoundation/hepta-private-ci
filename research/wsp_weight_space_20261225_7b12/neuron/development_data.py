"""Load only frozen original development inputs and original Actor sources."""
import gzip
import io
from pathlib import Path
import io_tools as c


def arrays(p, np):
    root=Path(p['dataset_root']);d=c.load(root/p['dataset']['file'],p['dataset'])
    assert d['worlds']==177 and d['states']==76984 and d['confirmation_data_used'] is False
    a={};n=d['states']
    for key,dtype,shape in (('out','<f8',(n,4)),('scores','<f8',(n,6)),('actions','u1',(n,)),('masks','u1',(n,6))):
        identity=d['global_arrays'][key]
        a[key]=np.frombuffer(c.read(root/identity['file'],identity),dtype=dtype).reshape(shape)
    a['masks']=a['masks'].astype(bool)
    a['bad']={}
    for law,identity in p['bad_masks'].items():
        raw=c.read(root/identity['file'],identity)
        a['bad'][law]=np.frombuffer(gzip.decompress(raw),dtype='u1').reshape(n,6).astype(bool)
        assert not a['bad'][law][np.arange(n),a['actions']].any()
    a['union']=a['bad']['learned']|a['bad']['independent']
    a['theta0']=np.frombuffer(c.read(root/p['parent_theta']['file'],p['parent_theta']),dtype='<f8').reshape(3,49)
    a['H']=np.concatenate([np.load(io.BytesIO(c.read(root/x['features']['file'],x['features'])),allow_pickle=False) for x in d['cases']])
    assert a['H'].shape==(n,49)
    model=c.load(p['parent_model']['file'],p['parent_model'])
    net=model['network'];w2=np.asarray(net['w2']);b2=np.asarray(net['b2'])
    assert np.array_equal(a['theta0'],np.column_stack((w2[:3],b2[:3])))
    a['belief_w2'],a['belief_b2']=w2[3],b2[3]
    return d,a,model


def interfaces(p,np):
    material=Path(p['materials'])
    for name,identity in p['material_files'].items():c.read(material/name,identity)
    wrapper=c.module(material/'fresh_interfaces_4304.py','adam_original_interfaces')
    return wrapper.load_interfaces(np,material/'source_closure')
