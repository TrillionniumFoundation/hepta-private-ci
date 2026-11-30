"""Re-solve each transmitted contract using the full closed-form He–Xiong pricing model."""
import argparse,dataclasses,importlib.util,json,sys
from pathlib import Path
import numpy as np


def imported(name,path):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod;spec.loader.exec_module(mod);return mod


def verify(root,price_code,rollover_code,paired_code,table_path):
    sys.path.insert(0,str(root))
    radial=imported('radial_wall_verifier',root/'radial_wall.py')
    pricing=imported('canonical_hx_full_quote',price_code)
    lamperti=imported('direct_quad_full_lamperti',rollover_code)
    paired=imported('original_paired_quotes',paired_code)
    table=json.loads(table_path.read_text());base=pricing.Prices(pricing.Contract())
    port=radial.RadialBoundaryPort(paired.Boundary(table),table)
    seeds=np.linspace(.25,.75,17);records=[]
    for p in seeds:
        y=np.array([[(p-.5)*4.]])
        nominal=float(port.transmit(y,1)[0,0])
        scale=nominal/base.boundary
        contract=dataclasses.replace(base.p,coupon=base.p.coupon*scale,principal=base.p.principal*scale)
        physical=pricing.Prices(contract);strike=physical.boundary*(1+1/physical.gamma)
        x=port.receiver_asset/physical.boundary-1
        lam=lamperti.RolloverCell(physical)
        q=lam.count(x,.20,.08,1.,1)[0]
        p_at_wall=physical.boundary/physical.gamma
        # At log-margin zero approximated physical derivative, two-step one-sided extrapolation.
        h=1e-5
        eq_slope=(-3*physical.equity(0.)+4*physical.equity(np.log1p(h))-physical.equity(np.log1p(2*h)))/(2*h*physical.boundary)
        axial=lam.price(x)
        benchmark=lamperti.RolloverCell(base).price(x)
        records.append(dict(target=float(p),transmitted_wall=nominal,repriced_wall=physical.boundary,coupon=contract.coupon,
                            face=contract.principal,put_strike=strike,hit_direct_original_closed_form_plus_quad=q,
                            equity_at_wall=physical.equity(0.),equity_smooth_pasting=eq_slope,
                            put_value_matching=p_at_wall-(strike-physical.boundary),put_smooth_pasting=-physical.gamma*p_at_wall/physical.boundary+1.,
                            normalized_prices_error=max(abs(axial[0]-benchmark[0]),abs(axial[1]-benchmark[1]))))
    err=dict(boundary=max(abs(r['transmitted_wall']-r['repriced_wall']) for r in records),
             hitting=max(abs(r['target']-r['hit_direct_original_closed_form_plus_quad']) for r in records),
             equity_value=max(abs(r['equity_at_wall']) for r in records),equity_slope=max(abs(r['equity_smooth_pasting']) for r in records),
             put_value=max(abs(r['put_value_matching']) for r in records),put_slope=max(abs(r['put_smooth_pasting']) for r in records),
             normalized_prices=max(r['normalized_prices_error'] for r in records))
    assert err['boundary']<5e-11 and err['hitting']<1e-7 and err['equity_slope']<1e-7
    assert max(err['equity_value'],err['put_value'],err['put_slope'],err['normalized_prices'])<5e-12
    return dict(baseline=dict(boundary=base.boundary,coupon=base.p.coupon,principal=base.p.principal),max_error=err,records=records)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for n in ('radial_directory','pricing','rollover','paired','table','result'):a.add_argument(n,type=Path)
    o=a.parse_args()
    z=verify(o.radial_directory,o.pricing,o.rollover,o.paired,o.table)
    with o.result.open('x') as f:json.dump(z,f,indent=2,sort_keys=True);f.write('\n')
    print(json.dumps(z['max_error']))
