"""Check every relay response, edge and local result. Publish numerical summaries only."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np
import score_batches as b

s,m,worker,check = b.s,b.m,b.worker,b.check


def check_waves(paths,dirpath):
    data = b.experiment.dataset(*paths)
    frozen = json.loads((m.HOME/"sparse_score.json").read_bytes())
    sent,received = [],[]
    size = []
    for j in range(4):
        a = (dirpath/f"send{j}.json").read_bytes()
        d = (dirpath/f"receive{j}.json").read_bytes()
        src,dst = json.loads(a),json.loads(d)
        check(src["cell"]==j==dst["cell"] and dst["stale_rejected"] is True)
        check(len(src["waves"])==len(dst["waves"])==2)
        check(m.encode(src)+b"\n"==a and m.encode(dst)+b"\n"==d)
        sent.append(src)
        received.append(dst)
        size.append([len(a),len(d)])
    results = {}
    for epoch,state in ((1,7),(2,3)):
        groups,routing,tag,indices,exact = b.round_data(data,epoch,state)
        token = tag.hex()
        layout = s.owners(4)
        old = frozen["states"][str(state)]
        check(old["old_diff"]==old["new_diff"]==0)
        check(all(groups[j]==sent[j]["waves"][epoch-1] for j in range(4)))
        check(old["endpoint_all"]==worker.LENGTH*4)
        ref = exact.argmax(axis=1)
        floating = m.top(b.experiment.p.infer(data[5][472:],*b.experiment.model_at(data,state)))
        check(np.array_equal(ref,floating))
        run = {}
        for level,(choices,edges,low,high) in routing.items():
            predicted = choices.argmax(axis=1)
            replies = [[] for _ in range(len(choices))]
            costs = []
            for j,ix in enumerate(indices):
                peer = received[j]["waves"][epoch-1]
                check(peer["version"]==token and peer["model_sha256"]==groups[j]["model_sha256"])
                report = peer["levels"][level]
                keys = np.flatnonzero(edges[:,j])
                check(report["n"]==len(keys))
                input_rows = worker.decode(groups[j]["requests"][level],len(keys)*s.REQUEST.size)
                check(sha256(input_rows).hexdigest()==report["request_sha256"])
                raw = worker.decode(report["replies"],len(keys)*s.REPLY.size)
                check(sha256(raw).hexdigest()==report["reply_sha256"] and len(raw)==len(keys)*s.REPLY.size)
                for k,t in enumerate(keys):
                    packet = raw[k*s.REPLY.size:(k+1)*s.REPLY.size]
                    a = int(ix[np.argmax(exact[t,ix])])
                    check(packet==s.REPLY.pack(tag,int(t),j,a,int(exact[t,a])))
                    replies[t].append(packet)
                costs.append({k:v for k,v in report.items() if k!="replies"})
            for t,packets in enumerate(replies):
                if edges[t].any():
                    predicted[t] = s.collect(packets,tag,t,np.flatnonzero(edges[t]),layout,low[t],high[t])
                else:
                    check(not packets and choices[t].sum()==1)
            check(np.array_equal(predicted,ref))
            expected = old["values"][level]
            check(edges.sum(axis=0).tolist()==expected["loads"]["4"])
            check(int(edges.sum())*155==expected["net"])
            run[level] = dict(local=expected["local"],edges=expected["edges"],wire=expected["net"],
                with_index=expected["with_index"],with_install=expected["with_index"]+old["endpoint_all"],
                actions=m.digest(predicted.tolist()),cases=len(predicted),responses=costs)
        results[str(epoch)] = dict(state=state,version=token,by_level=run)
    return dict(waves=results,json_bytes=size,application_model_total=worker.LENGTH*4,
                direct_network=False,training_on_peers=False,independent_users=False,production=False)


if __name__=="__main__":
    print(m.encode(check_waves(list(map(Path,sys.argv[1:5])),Path(sys.argv[5]))).decode())
