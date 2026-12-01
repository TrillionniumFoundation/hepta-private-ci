"""Build the immutable original-security samples used by formula_lab (stdlib)."""
from dataclasses import asdict
import json
from pathlib import Path
from _native_prices import RolloverCell


def main():
    c=RolloverCell()
    n=1024
    d0=c.amortized+c.terminal
    e1=c.equity(1.)
    l0=d0-c.bond(0.)
    x=[2*i/n for i in range(n+1)]
    result=dict(origin="He and Xiong (2012), Table I, original equilibrium equity and finite-maturity bond",
                units="E=equity/E(log margin 1); L=(nondefaultable bond-native bond)/L(raw margin 0)",
                params=asdict(c.params),boundary=c.boundary,nondefaultable=d0,equity_unit=e1,loss_unit=l0,
                margin_min=0.,margin_max=2.,intervals=n,E=[c.equity(t)/e1 for t in x],
                L=[(d0-c.bond(t))/l0 for t in x])
    p=Path(__file__).with_name("price_table.json")
    p.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")


if __name__=="__main__":
    main()
