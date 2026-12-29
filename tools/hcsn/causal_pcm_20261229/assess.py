"""Fixed one-speaker follow-up. No per-utterance coefficients leave memory."""
from packet import *
import pcm
sys.path.insert(0,str(HERE.parent/'causal_pcm_control_20261229'))
import compare as panel


def audit(folder,speaker):
    X,n=data(folder,speaker)
    check(int(n.sum())==dict(theo=190330,yweweler=180493)[speaker],'length')
    with tempfile.TemporaryDirectory() as td:
        op=Native(td)
        result=[]
        for L in (32,64):
            original=replay(X,n,L,op)
            packet=compare(X,n,L,op)
            words=compress_packet(X,2*L)
            actual,err=read_event(from_wire(to_wire(event(words,op)),L))
            check(np.array_equal(words,actual),'transport')
            pred=decompress_packet(actual)
            check(packet['normal']==packet['matched_17'] and err<.5,'identity')
            data_out={}
            def add(name,bits,q):
                check(name not in data_out,'name')
                pair=panel.compare(X,n,pred,q)
                data_out[name]=dict(nominal_bits=bits,quality=panel.metrics(X,q,n),pair=pair,
                    passed=bool(pair['snr_gain']>.1 and pair['wins']>=48 and pair['p']<.05))
            add('silence',0,np.zeros_like(X))
            add('swapped',48*L,np.roll(pred,-1,0))
            add('original',48*L,decode(encode(X,L)))
            add('direct_17',34*L,decompress_packet(words))
            add('direct_24',48*L,decompress_packet(compress_packet(X,L*2,24),24))
            for name,bits,q in panel.controls(X,L):add(name,bits,q)
            group=('silence','swapped','original','packed24_s4')
            passed=all(data_out[k]['passed'] for k in group)
            result.append(dict(L=L,original=original,candidate=packet,quality=panel.metrics(X,pred,n),
                      controls=data_out,utility=passed,unique_value=data_out['direct_17']['passed'] and
                      data_out['direct_24']['passed']))
    return dict(speaker=speaker,targets=int(n.sum()),native=op.report,results=result,actions=0,trained=False)


if __name__=='__main__':
    for line in (HERE/'FREEZE.sha256').read_text().splitlines():
        val,path=line.split()
        check(hashlib.sha256((HERE/path).read_bytes()).hexdigest()==val,'changed '+path)
    print(json.dumps(audit(Path(sys.argv[1]),sys.argv[2]),indent=2,allow_nan=False))
