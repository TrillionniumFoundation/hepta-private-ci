"""Restore only SHA-256 pinned inputs from local files, Git objects or GitHub."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import subprocess
from urllib.request import urlopen
import old_flow
import qvi_replay


def restore(pin, base, digests, destination, args):
    for name, expected in digests.items():
        out = destination / name
        if out.exists():
            if sha256(out.read_bytes()).hexdigest()!=expected:
                raise ValueError(f"mismatch in existing input {out}")
            continue
        if args.local:
            raise FileNotFoundError(out)
        path = base+"/"+name
        ref = pin+":"+path
        saved = subprocess.run(["git","-C",str(args.repo),"cat-file","blob",ref],capture_output=True)
        if saved.returncode == 0:
            raw = saved.stdout
        else:
            with urlopen(f"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/{pin}/{path}",
                         timeout=90) as response:
                raw = response.read()
        if sha256(raw).hexdigest()!=expected:
            raise ValueError(f"mismatch in retrieved input {name}")
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as stream:
            stream.write(raw)
        print("verified",out)


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--repo",default=Path("."),type=Path)
    parser.add_argument("--audio",default=Path("../audio"),type=Path)
    parser.add_argument("--prior",type=Path,help="Also restore old model sources and fixtures here.")
    parser.add_argument("--local",action="store_true",help="Verify existing files only.")
    args=parser.parse_args()
    folder="research/hcsn_boundary_flow_20261214"
    restore(old_flow.UPSTREAM,folder+"/data/audiomnist_6x16_v1",old_flow.DATA,args.audio,args)
    if args.prior:
        restore(old_flow.UPSTREAM,folder,old_flow.PINS,args.prior,args)
        restore(qvi_replay.BASE,"codex-rs/hepta-neuron/fixtures/hcsn_qvi",qvi_replay.PINS,args.prior,args)
