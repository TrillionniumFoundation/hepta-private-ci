"""Explicit original contracts for which equity and finite-maturity debt paste at the shareholders' wall."""
import argparse
from dataclasses import replace,asdict
from itertools import product
import json
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from native_credit import first_derivative
from principal import load_engine


def solve_contract(eng,p):
    # Evaluate the homogeneous wall map at two independent legal coefficient pairs.
    bd=eng.Prices(replace(p,coupon=0.,principal=1.)).boundary
    unit=eng.Prices(replace(p,coupon=1.,principal=1.))
    bc=unit.boundary-bd
    f,g=first_derivative(unit,0.),first_derivative(unit,unit.q)
    k=np.exp(-unit.q*p.maturity)
    rows=np.array([[bc,bd],[(k*f-g)/unit.q,-k*f]])
    determinant=np.linalg.det(rows)
    if abs(determinant)<1e-11:return None
    C,D=np.linalg.solve(rows,[1.,p.recovery*(1-g)])
    # B=1. Slacks in their original contract units.
    slack=[C,D,D-p.recovery,C-unit.q*p.recovery,
           -p.payout+(1-p.tax)*C+(D-p.recovery)/p.maturity]
    return dict(coupon=float(C),principal=float(D),slack=slack,
                feasible=bool(min(slack)>1e-9),determinant=determinant)


def check(eng,p,row):
    C,D=row['coupon'],row['principal'];result=[]
    for target_B in [1.,67.44151539060366,100.]:
        q=eng.Prices(replace(p,coupon=C*target_B,principal=D*target_B))
        B=q.boundary;R=p.recovery*B/p.maturity;eps=1e-5
        stock=[-.0001,0.,.0001,.01,.1,.35,.75,1.,2.]
        sr=(q.bond(0.)*(-3)+4*q.bond(eps)-q.bond(2*eps))/(2*eps)
        se=(-3*q.equity(0.)+4*q.equity(eps)-q.equity(2*eps))/(2*eps)
        f,g=first_derivative(q,0.),first_derivative(q,q.q)
        bond_prime=-q.A*f+(R-q.c/q.q)*g
        result.append(dict(wall=B,target_B=target_B,bond_at_wall=q.bond(0.),repayment_at_wall=R,
            bond_derivative_fd=sr,bond_derivative_closed=bond_prime,immediate_recovery_derivative=R,
            equity_derivative_fd=se,
            prices=[dict(log_asset_margin=u,equity=q.equity(u),credit_shortfall=q.credit_loss(u)) for u in stock]))
        assert abs(B/target_B-1)<1e-10 and abs(bond_prime/R-1)<1e-9
        assert abs(sr-R)/target_B<1e-6 and abs(se)/target_B<1e-6
    return result


def run(eng):
    p=eng.Contract();base=asdict(p)
    rates=[.02,.05,.08];pays=[.005,.02,.04];vols=[.12,.23,.40]
    mats=[.25,1.,3.,7.];recs=[.20,.40,.60,.80,.95];taxes=[0.,.15,.27,.40];prem=[0.,.01,.03,.08,.20]
    keys=['r','payout','sigma','maturity','recovery','tax','premium']
    options=[rates,pays,vols,mats,recs,taxes,prem]
    ranges=np.asarray([max(a)-min(a) for a in options])
    variants=[];positive=0;regular=0;total=0;coupon_ok=0
    for vals in product(*options):
        pp=replace(p,**dict(zip(keys,vals)));total+=1;row=solve_contract(eng,pp)
        if row is None:continue
        regular+=1;coupon_ok+=(row['coupon']>=0)
        if not row['feasible']:continue
        positive+=1;delta=np.abs(np.asarray(vals)-[base[k] for k in keys])
        dist=(int(np.sum(delta>1e-10)),float((delta/ranges).sum()))
        variants.append((dist,dict(zip(keys,vals)),row))
    variants.sort(key=lambda y:y[0])
    premium_rows=[];cut=[]
    for eta in np.linspace(0.,.40,801):
        ans=solve_contract(eng,replace(p,premium=eta))
        premium_rows.append(dict(premium=float(eta),**ans))
    for a,b in zip(premium_rows[:-1],premium_rows[1:]):
        if a['feasible']!=b['feasible']:
            cut.append(brentq(lambda k:min(solve_contract(eng,replace(p,premium=k))['slack']),a['premium'],b['premium']))
    result=dict(total_grid=total,nonsingular=regular,nonnegative_coupon=int(coupon_ok),strictly_feasible=positive,
                premium_scan_count=len(premium_rows),premium_positive_count=sum(a['feasible'] for a in premium_rows),
                premium_feasibility_changes=cut,premium_scan=[premium_rows[i] for i in [0,20,100,200,400,600,800]],
                closest=[])
    for dist,chg,row in variants[:6]:
        result['closest'].append(dict(distance=dist,parameters=chg,normalized_solution=row,reprice=check(eng,replace(p,**chg),row)))
    return result

if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ['pricer','out']:a.add_argument(k,type=Path)
    args=a.parse_args();args.out.write_text(json.dumps(run(load_engine(args.pricer)),indent=2)+'\n')