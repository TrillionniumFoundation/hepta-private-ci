"""Qualified inference via the unchanged Rust model, inclusive of candidate reload."""
from fit import *
from tempfile import TemporaryDirectory
import subprocess
SEAL='f4f02a97a5c74e5d8f55b97148a1455d7306698754397ddef0f7c43571ae151a'
SOURCE=Path('codex-rs/hepta-neuron/src/hcsn_qvi.rs')
RUST='dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28'
LOGITS=['fd39bbf532769494bf90e38c403e59051c1e5b54415d508e361f314def079505','8572e98e2d0d3eb1fa79b4421b91ac9fbd926018ee5b30cc78415d5621c352cc']
def quality(a,y,old):
    z=a[:,8:18]
    k=z.argmax(1)
    m=old.argmax(1)
    return dict(hits=int(sum(k==y)),ce=loss(z,y),flips=int(sum(k!=m)),
        recovered=int(sum((k==y)&(m!=y))),lost=int(sum((k!=y)&(m==y))),
        max_mass=float(a[:,26].max()),minimum=float(a[:,27].min()),
        logits=sha(z.tobytes()),labels=sha(k.astype('u1').tobytes()))
def rust(path,out):
    start=time.perf_counter_ns()
    arg=['./collect','held/validation_inputs.bin',str(path),str(out)]
    z=subprocess.run(arg,capture_output=True,timeout=120,check=True)
    elapsed=(time.perf_counter_ns()-start)/1.e6
    assert not z.stderr and z.stdout.startswith(b'1495 ')
    return np.frombuffer(out.read_bytes(),'<f8').reshape(1495,28),elapsed
def main(root):
    data(SOURCE,RUST)
    engine=sha(Path('collect').read_bytes())
    seal=json.loads(data(root/'train.json',SEAL))
    assert seal['source']==sha(Path('fit.py').read_bytes()) and not seal['active']
    assert seal['protocol']==sha(Path('PROTOCOL.zh.md').read_bytes())
    y,F=read('validation')
    rec=dict(train=SEAL,rust_source=RUST,loader=sha(Path('collect.rs').read_bytes()),
           code=sha(Path(__file__).read_bytes()),binary=engine,torch_files=LOGITS,verification={},
           arms={},parents=[],observations=len(y),applied=False)
    E=json.loads((P/'TRAINED_EXPORT.json').read_bytes())
    results={}
    for i,f in enumerate(F):
        tag=TAGS[i]
        logits=data(P/(tag+'.torch_logits.bin'),LOGITS[i])
        assert logits[:16]==b'HCSNP01\0'+struct.pack('>II',1495,10)
        gold=np.frombuffer(logits,dtype='<f4',offset=16).reshape(1495,10)
        predicted=f[:,8:18]
        err=np.abs(gold-predicted)
        maximum,rms=float(err.max()),float(np.sqrt((err**2).mean()))
        assert maximum<[.00003,.0002][i] and rms<[.000004,.00003][i]
        assert np.array_equal(gold.argmax(1),predicted.argmax(1))
        assert E['models'][i]['model_sha256']==MODEL[i]
        reported=E['models'][i]['torch_predictions_sha256']
        rec['verification'][tag]=dict(max=maximum,rms=rms,
          export_field_equals_file=reported==sha(logits),export_field_equals_payload=reported==sha(logits[16:]),
          export_field_equals_f64_payload=reported==sha(gold.astype('<f8').tobytes()),
          export_field_equals_argmax_i64=reported==sha(gold.argmax(1).astype('<i8').tobytes()),
          export_field_equals_argmax_u8=reported==sha(gold.argmax(1).astype('u1').tobytes()))
        base=quality(f,y,predicted)
        assert base['hits']==[1135,1357][i]
        rec['parents'].append(base)
    for arm,info in sorted(seal['arms'].items()):
        i=int(arm[0])
        old=parent(i)
        child=data(root/(arm+'.hcsnq'),info['digest'])
        assert len(child)==len(old)==1526 and child[:806]==old[:806]
        f=F[i]
        with TemporaryDirectory(dir=root) as td:
            path=Path(td)/'shadow.hcsnq'
            with path.open('xb') as g:g.write(old)
            try:
                path.write_bytes(child)
                assert path.read_bytes()==child
                raw,ms=rust(path,Path(td)/'result.bin')
                assert path.read_bytes()==child
                assert np.array_equal(raw[:,:8],f[:,:8]) and np.array_equal(raw[:,18:],f[:,18:])
                W=np.frombuffer(child,dtype='<f8',offset=806).reshape(9,10)
                assert np.abs(f[:,:8]@W[:8]+W[8]-raw[:,8:18]).max()<1.e-11
                entry=quality(raw,y,f[:,8:18])
                entry['wall_ms']=ms
                results[arm]=raw[:,8:18].copy()
            finally:
                path.write_bytes(old)
                assert path.read_bytes()==parent(i)==old
            restored,cost=rust(path,Path(td)/'restore.bin')
            assert restored.tobytes()==f.tobytes()
            entry.update(restored=True,restore_ms=cost)
        print(arm,entry['hits'],round(entry['ce'],6),flush=True)
        if arm.endswith('closed'):entry['different_vs_4096']=int(sum(
            results[arm].argmax(1)!=results[arm.replace('closed','adam4096')].argmax(1)))
        rec['arms'][arm]=entry
    assert len(rec['arms'])==14 and sha(Path('collect').read_bytes())==engine
    print(rec['verification'],dump(root/'evaluation.json',rec))
if __name__=='__main__':main(Path(sys.argv[1]))
