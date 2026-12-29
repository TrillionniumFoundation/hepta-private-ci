"""Compare an interrupted private stream with one deterministic complete replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from energy import HEADER,N,RECORD,check,sha


def compare(partial,full,receipt):
    meta=json.loads(receipt.read_bytes())
    live=full/'sealed.bin'
    prior=partial/'sealed.bin'
    n=HEADER.size+RECORD[0]*RECORD[1]*8+32
    reference=live.read_bytes()
    check(len(reference)==n*N and sha(reference)==meta['receipt']['stream'],'complete stream')
    data=prior.read_bytes()
    count,tail=divmod(len(data),n)
    check(count<=N and data==reference[:len(data)],'prefix changed')
    digests=sha256()
    for t in range(count):
        frame=data[t*n:(t+1)*n]
        checksum=sha256(frame[:-32]).digest()
        check(frame[-32:]==checksum and checksum.hex()==meta['receipt']['seals'][t],'committed prefix')
        digests.update(checksum)
    extra={}
    for f in sorted(partial.glob('anchor_*.bin')):
        target=full/f.name
        check(target.is_file() and target.read_bytes().startswith(f.read_bytes()),'saved anchor')
        extra[f.name]=sha(f.read_bytes())
    a=partial/'probes.bin'
    b=full/'probes.bin'
    probes=a.read_bytes() if a.is_file() else b''
    check(b.read_bytes().startswith(probes),'older probes')
    return dict(receipt=sha(receipt.read_bytes()),committed_frames=count,partial_bytes=tail,chain=digests.hexdigest(),
                prefix=sha(data),anchors=extra,probes=sha(probes),probe_bytes=len(probes),
                added_observations=0,contributed_new_scores=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('partial','full','receipt'):cli.add_argument(name,type=Path)
    args=cli.parse_args()
    print(json.dumps(compare(args.partial,args.full,args.receipt),indent=2,sort_keys=True))
