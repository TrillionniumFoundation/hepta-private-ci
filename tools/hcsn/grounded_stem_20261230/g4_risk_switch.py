"""Post-score θ boundary audit. This is exploratory and leaves all frozen scores intact."""
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

if __package__:
    from . import g4_risk as g, joint_clock as c, joint_clock_eval as j
else:
    import g4_risk as g
    from tools.hcsn.grounded_stem_20261230 import joint_clock as c, joint_clock_eval as j


def main():
    here = Path(__file__).resolve().parent
    source = (here/"g4_risk_results.json").read_bytes()
    report = json.loads(source)
    records = {}
    for sn,part in report["results"].items():
        n = int(sn)
        records[sn] = {}
        for name,case in part["cases"].items():
            drives = np.array(report["source"]["sequences"][name]["drives"])[:,:n]
            ds,hs = c.physical(drives)
            tables = g.online_sequence(hs)
            digest = sha256(np.ascontiguousarray(tables,dtype="<f8")).hexdigest()
            g.check(digest == case["online_checks"]["table_sha256"], "wrong online table")
            changes = []
            max_error = 0.
            for step, table in enumerate(tables):
                speed = j.CLOCK[step]
                for cell in range(1,g.CELLS):
                    boundary = cell*g.WIDTH*speed
                    for a in range(1 << n):
                        before = g.theta_rates(table,a,np.nextafter(boundary,0.),speed)*speed
                        after = g.theta_rates(table,a,boundary,speed)*speed
                        max_error = max(max_error, float(max(abs(before-table[cell-1,a]))),
                                        float(max(abs(after-table[cell,a]))))
                        if max(abs(after-before)) > 1e-11:
                            changes.append(dict(step=step,cell=cell,state=a,theta=boundary,
                                speed=speed,delta_l1=float(np.sum(abs(after-before))),
                                before={str(i):float(x) for i,x in enumerate(before) if x > 1e-11},
                                after={str(i):float(x) for i,x in enumerate(after) if x > 1e-11}))
            g.check(max_error < 1.e-11 and len(changes)==case["online_checks"]["within_step_state_changes"],
                    "θ boundary mismatch")
            collapsed = [np.broadcast_to(t[0],t.shape) for t in tables]
            _,cov = g.read(g.moments(ds,hs,collapsed),n)
            W = g.roles(n)
            score = float(np.trace(W@cov@W.T))
            records[sn][name] = dict(transitions=changes,max_rate_error=max_error,
                online=case["methods"]["online"]["J"],hold_first=score,
                hold_first_minus_online=score-case["methods"]["online"]["J"])
    return dict(pre_registered=False, source_sha256=sha256(source).hexdigest(),results=records)


if __name__ == "__main__":
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
