"""Fixed official URLs and hashes; reuse previously qualified serial transport."""
import gzip
import io
import struct
import time

from execution_io import sha
from public_transport import download


def prepare(root, spec, receipts):
    start=time.process_time();wall=time.perf_counter()
    for item in spec['checkpoints']:
        target=root/'original'/item['path']
        target.parent.mkdir(parents=True,exist_ok=True)
        url='https://raw.githubusercontent.com/'+spec['repository']+'/'+spec['commit']+'/'+item['path']
        raw=download(url,item['bytes']+1024,receipts,item['path'])
        assert len(raw)==item['bytes'] and sha(raw)==item['sha256']
        import hashlib
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==item['Git_blob_sha1']
        with target.open('xb') as f:f.write(raw)
    for dataset in ['MNIST','Fashion-MNIST']:
        prepare_dataset(root,dataset,True,spec,receipts)
    return {'CPU_seconds':time.process_time()-start,'wall_seconds':time.perf_counter()-wall,
            'public_checkpoint_downloads':3,'official_train_files':4,'test_files':0}


def prepare_dataset(root,dataset,train,spec,receipts):
    prefix='train' if train else 't10k';expected=60000 if train else 10000
    for suffix,magic,header in [('-images-idx3-ubyte',2051,16),('-labels-idx1-ubyte',2049,8)]:
        name=prefix+suffix;item=spec['data'][dataset][name]
        compressed=download(item['url'],40<<20,receipts,dataset+'/'+name+'.gz')
        with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:raw=stream.read((60<<20)+1)
        assert len(raw)<=60<<20 and sha(raw)==item['sha256']
        assert struct.unpack('>II',raw[:8])==(magic,expected)
        assert len(raw)==header+expected*(784 if magic==2051 else 1)
        if magic==2051:assert struct.unpack('>II',raw[8:16])==(28,28)
        target=root/'data'/dataset/name;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write(raw)
        receipts.append({'decoded_input':dataset+'/'+name,'bytes':len(raw),'sha256':sha(raw),'official_test':not train})


def load_test(root,dataset,spec,np):
    result=[]
    for suffix,header in [('-images-idx3-ubyte',16),('-labels-idx1-ubyte',8)]:
        name='t10k'+suffix;raw=(root/'data'/dataset/name).read_bytes()
        assert sha(raw)==spec['data'][dataset][name]['sha256']
        value=np.frombuffer(raw,dtype=np.uint8,offset=header)
        result.append(value.reshape(10000,28,28) if header==16 else value)
    return result
