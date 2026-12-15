"""Materialise private blind tasks on the two fit days. Never export the table."""
from pathlib import Path
import json
import hashlib
import os
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'price'))
from route import Circuit,np,norm,SCALE

ARMS=('weights','moment','protected','permuted','rotated')
def subset(c):
    # A single shortlist is shared. It is informed even for weights-only.
    order=lambda a,n:np.argsort(-abs(a),kind='stable')[:n]
    return np.unique(np.r_[order(c.g,20),order(c.A,5),order(c.D,5)])

def coordinates(c,name):
    s=subset(c)
    rng=np.random.default_rng(49155 if name!='rotated' else 1813771)
    return rng.permutation(s)

def prompt(c,name):
    ids=coordinates(c,name)
    lines=[
    'You are editing a real scalar scoring network with 768 hidden features. Each of seven alternatives has its own feature vector h. The same row (W + B A) scores all alternatives. The raw winner is argmax. The observed scores vary excessively across alternatives. Try to reduce the centered score energy to improve unseen log loss while keeping old winners unchanged.',
    'You have one shot. No outside information, computation tools, code, or follow-up observations. You can approximate using mental math. The editor fixes the new scalar B to +0.05. Give exactly seven distinct listed IDs with their REPLACEMENT A scalar. Use integer thousandths in the JSON. So -235 means A=-0.235, not a delta. No clipping or projection will be applied. All unlisted A values stay as they are.',
    'For numerical feasibility, the sum of squares of your seven NEW values in normal units should be at most 0.835. Try to use most of the budget. The actual guards are L2 change of the raw factors <=1, distance of B*A to the prior effective row <=0.04860. The table rounds values. The shortlist is shared and enriched for candidate coordinates using earlier observations. Do not assume that order carries information.',
    f'Current B={c.B:.6g}. W is the frozen standalone score coefficient, A is the current factor.']
    columns=['ID','W','A']
    data=[c.a.w[ids]-c.p[ids],c.A[ids]]
    if name!='weights':
        g=c.g[ids]
        if name=='permuted': g=np.random.default_rng(91350).permutation(g)
        columns+=['G']
        data.append(g)
        lines+=['G = normalized sum over fit inputs of centered hidden feature times centered frozen score. Negative dot product with G points toward lower centered score energy. No labels were used.']
    if name in ('protected','permuted','rotated'):
        D=.05*c.D
        off=c.D@(SCALE*c.A-c.p)+c.delta
        columns+=['P']
        data.append(D)
        lines+=[f'P is 0.05 times the feature contrast for a close, previously winning alternative. To keep it, ensure {off:.7f} + SUM P * (new_A - old_A) > 0, preferably with a small positive buffer. There might be other unseen constraints.']
    lines+=['Return only a JSON array of seven [ID,integer] pairs.',' '.join(columns)]
    for j,row in enumerate(zip(*data)):
        lines.append(str(j)+' '+' '.join(f'{v:+.6f}' for v in row))
    return '\n'.join(lines)+'\n'

def issue(root,dest):
    os.umask(0o077)
    c=Circuit(root)
    out={}
    for name in ARMS:
        body=prompt(c,name).encode()
        (dest/(name+'.txt')).write_bytes(body)
        out[name]=hashlib.sha256(body).hexdigest()
    return out

if __name__=='__main__':
    print(json.dumps(issue(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
