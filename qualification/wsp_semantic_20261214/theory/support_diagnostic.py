"""Audit the declared shrink8 pool, separating absent inputs from quote gaps.

This reconstructs the source-cell identity from the original native law's exact
count formula. It never removes quote gaps attached to an available input.
"""
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,json
from pwlin import FiniteLaw,compile_model,rat


def restrict_available_pool(raw):
    out=deepcopy(raw);diagnostics=[];initial=None
    for t,level in enumerate(raw['levels']):
        keys=sorted(level,key=int);n=len(level[keys[0]])
        assert keys==['0','1','2','3','4'] and all(len(level[c])==n for c in keys)
        sources=[]
        for j in range(n):
            cells=[]
            for c in keys:
                num,den=map(int,level[c][j]['p'].split('/'))
                assert num in(8,n+8)
                if num==n+8:cells.append(int(c))
                z=level[c][j];w=level['0'][j]
                assert all(z[k]==w[k]for k in('gross','cost','gap','next'))
            assert len(cells)==1;sources.append(cells[0])
        available=[j for j,c in enumerate(sources)if c!=4];na=len(available)
        assert na>0
        if t==0:initial={str(c):str(F(sources.count(c),n))for c in range(5)}
        summaries=[]
        for c in keys:
            row=level[c];local=sources.count(int(c))
            assert all(int(z['p'].split('/')[1])==(local+8)*n for z in row)
            sums=dict(cell=int(c),local_count=local,
                local_quote_gaps=sum(z['gap']for j,z in enumerate(row)if sources[j]==int(c)),
                original_gap_probability=str(sum(rat(z['p'])for z in row if z['gap'])),
                imported_no_input_mass=str(sum(rat(z['p'])for j,z in enumerate(row)if sources[j]==4)))
            if c!='4':
                new=[]
                for j in available:
                    z=deepcopy(row[j]);z['p']=str(F(8+(na if sources[j]==int(c)else 0),(local+8)*na));new.append(z)
                out['levels'][t][c]=new
                sums['restricted_gap_probability']=str(sum(rat(z['p'])for z in new if z['gap']))
            summaries.append(sums)
        diagnostics.append(dict(t=t,hours=n,available_inputs=na,no_input_rows=n-na,
            quote_gap_with_input=sum(level['0'][j]['gap']for j in available),cells=summaries))
    out['initial']=initial
    return out,diagnostics


def summary(raw):
    m=FiniteLaw(raw);c=compile_model(m)
    trade=[(q[j],t,k,(0,1,-1)[j])for(t,k),q in c.first_q.items()if k not in m.unavailable for j in(1,2)]
    peak,t,k,a=max(trade)
    return dict(objective=m.objective,initial=raw['initial'],value=str(c.value),value_decimal=float(c.value),
        initial_cell_values={str(k):str(v)for(t,k),v in c.V.items()if t==0},
        best_first_trade_value=str(peak),best_first_trade_value_decimal=float(peak),best_first_trade=dict(t=t,cell=k,action=a),
        positive_first_trade_states=sum(max(q[1:])>q[0]for(t,k),q in c.first_q.items()if k not in m.unavailable))


def main():
    p=argparse.ArgumentParser();p.add_argument('audit',type=Path);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();data=args.audit.read_bytes();obj=json.loads(data);rows=[]
    for name in('selected','original','drift'):
        raw=obj[name+'_model'];fixed,diag=restrict_available_pool(raw)
        old=summary(raw);new=summary(fixed)
        row=dict(name=name,source_model=old,available_pool_model=new,diagnostics=diag,
            scope='prespecified support-consistent B-only pooling diagnostic; no held-out labels used; true quote gaps retained')
        rows.append(row);print(json.dumps({k:v for k,v in row.items()if k!='diagnostics'},ensure_ascii=False),flush=True)
    args.output.write_text(json.dumps(dict(source_sha256=hashlib.sha256(data).hexdigest(),models=rows),indent=2)+'\n')


if __name__=='__main__':main()
