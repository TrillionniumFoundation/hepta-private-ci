"""Only run after all observed panels close. Recreate C and extension labels on the owner host."""
import sys
from reg121_source import fetch,split
from reg121_freeze import read,confirm,sets
from lineage_source import wire,digest,check

if __name__=="__main__":
    frame,truth=split(fetch())
    check(confirm(frame)==read("freeze"))
    keys=[uid for tag,uid,text in frame["tasks"]]
    check(digest(keys)==read("frozen")["orders"])
    plan=sets(read("frozen")["results"])
    assigned={k:[digest([keys[j] for j in slot["a"]+slot["b"]+[slot["c"]]])
                 for slot in group["slots"]] for k,group in plan.items()}
    sys.stdout.buffer.write(wire(dict(assigned=assigned,frame=digest(frame),orders=digest(keys),
                             labels="".join(str(truth[k]) for k in keys))))
