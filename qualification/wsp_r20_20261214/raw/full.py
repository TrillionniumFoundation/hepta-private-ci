"""Full 768-column blind proposals. No activation shortlist. Do not publish prompts."""
from prompts import Circuit, np, Path, hashlib, sys, os, json
from assess import HERE, inspect, law, Engine
def order(arm):
    return np.random.default_rng(77833 if arm=='full' else 109567).permutation(768)
def issue(path,out):
    os.umask(0o077)
    c=Circuit(path)
    pins={}
    for arm in ('full','reordered'):
        rows=['You are editing an actual scoring model. Each input has seven alternative feature vectors of width 768. The shared scorer is (W + B A) dot feature, its logits vary too much between alternatives. Reduce score energy across unseen inputs while trying to preserve the winners. No observations, outcomes or activations are available. All 768 coordinates appear, shuffled independently of data. Only weights are shown.',
        'Select exactly 7 distinct IDs and their replacement A values, integer thousandths, example [330,-241] means set A at 330 to -0.241. Leave all others unchanged. New B is fixed by the editor to 0.05. Sum of squares of the seven NEW A values in normal units should not exceed 0.835. Try to use most of the budget. The editor also checks actual L2 raw change <=1 and effective row constraint. No automatic adjustment. One attempt. Use no computation tools, code or outside information.',
        f'Current B is {c.B:.7g}. Return only a JSON array of seven [id,integer] pairs. Table columns: ID W A']
        for j,i in enumerate(order(arm)):
            rows.append(f'{j} {c.a.w[i]-c.p[i]:+.6f} {c.A[i]:+.6f}')
        b=('\n'.join(rows)+'\n').encode()
        (out/(arm+'.txt')).write_bytes(b)
        pins[arm]=hashlib.sha256(b).hexdigest()
    return pins
if __name__=='__main__':
    print(json.dumps(issue(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
