"""Stamp the service CPU clocks before writing each frame. Persist after the end frame."""
from pathlib import Path
import sys
from sample_peer_profile import Peer,usage
from lineage_source import wire
import reg72_peer


class Trace(Peer):
    clocks=[]

    def send(self,value):
        self.clocks.append([value[0],usage()])
        super().send(value)


if __name__=="__main__":
    reg72_peer.Peer=Trace
    folder=Path(sys.argv[2])
    try:
        reg72_peer.main(sys.argv[1],folder,int(sys.argv[3]),sys.argv[4])
    finally:
        if folder.is_dir():
            with (folder/"local_usage.json").open("xb") as f:
                f.write(wire(Trace.clocks))
