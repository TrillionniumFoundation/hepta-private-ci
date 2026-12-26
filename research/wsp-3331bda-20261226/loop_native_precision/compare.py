"""Cross-check the native CPU receipt against emulation and Boolean evolution."""
from pathlib import Path
import sys
import json
import hashlib
from copy import deepcopy
import numpy as np
import probe
import check

HERE=Path(__file__).resolve().parent


def compare(root):
    torch_file=HERE/'torch.json'
    simulated_file=HERE/'smoke.json'
    status=check.check(torch_file)
    assert status['backend']=='torch_cpu' and status['common36_verified']
    assert check.check(simulated_file)['backend']=='numpy_storage_emulator'
    native,sim=(json.loads(p.read_bytes()) for p in (torch_file,simulated_file))
    assert set(native['runs'])==set(sim['runs'])==set(check.BASE+check.EXTRA)
    assert native['threads']==2 and native['interop']==1
    probe.np=np
    weights,_,_=probe.read(root)
    exact=[]
    exceptions={}
    for name,raw in native['runs'].items():
        left,right=deepcopy(raw),deepcopy(sim['runs'][name])
        del left['seconds'],right['seconds']
        if left==right:
            exact.append(name)
            continue
        assert name in ('fp16_original_raw','fp16_shift_raw')
        assert left['status']==right['status']=='nonfinite_softmax'
        digest=left['geo'].pop('prob_sha')
        other=right['geo'].pop('prob_sha')
        assert left==right
        # Recompute the NaN mask, never normalize away finite differences.
        op=probe.Ops('fp16',False)
        variant=name.split('_')[1]
        w={k:op.tensor(x) for k,x in probe.edit(weights,variant).items()}
        rr,cc=np.divmod(np.arange(900),30)
        h=op.cast(op.cast(w['emb.row'][rr]+w['emb.col'][cc])+w['emb.char'][0])
        p,summary=probe.attention(op,w,h,'raw')
        assert summary['prob_sha']==other
        bits=p.view(np.uint32)
        mask=np.isnan(p)
        assert int(mask.sum())==left['geo']['invalid']*900
        assert np.all(bits[mask]==0x7fc00000)
        bits[mask]^=np.uint32(0x80000000)
        assert hashlib.sha256(p.tobytes()).hexdigest()==digest
        exceptions[name]=dict(nan_words=int(mask.sum()),only_nan_sign_changed=True)
    assert len(exact)==8 and len(exceptions)==2
    return dict(script=probe.hashfile(Path(__file__)),native=probe.hashfile(torch_file),
                simulation=probe.hashfile(simulated_file),matching_except_timing=sorted(exact),
                nonfinite_exceptions=exceptions,oracle=probe.hashfile(HERE/'oracle.json'),
                common36_verified=status['common36_verified'])


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path('/tmp/loop-wsp-faa5fa4f')
    print(json.dumps(compare(root),sort_keys=True,separators=(',',':')))
