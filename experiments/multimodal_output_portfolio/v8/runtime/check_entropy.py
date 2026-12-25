"""Independent fixed-point entropy checks on Linux with Python and rustc."""
import json
from decimal import Decimal,localcontext
from math import nextafter,fsum
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory


def cases():
    yield [1.0]+[0.]*15
    yield [1/16]*16
    for k in range(1,1075):
        p=2.0**-k
        yield [1-p,p]+[0.]*14
    for k in range(102):
        p=2.0**-k
        for y in [nextafter(p,0),nextafter(p,1)]:
            yield [1-y,y]+[0.]*14
    rng=Random(1410007)
    for index in range(500):
        raw=[rng.gammavariate((.04,.1,1.,7.)[index%4],1) for _ in range(16)]
        yield [y/fsum(raw) for y in raw]


def main():
    rows=list(cases())
    path=json.dumps(str(Path(__file__).resolve().with_name("entropy.rs")))
    src='#[path='+path+'] mod entropy;\n'+r"""
fn main(){
    for line in std::io::stdin().lines(){
        let p:Vec<f64>=line.unwrap().split_whitespace().map(|v|v.parse().unwrap()).collect();
        println!("{}",entropy::entropy(&p.try_into().unwrap()));
    }
}
"""
    with TemporaryDirectory() as tmp:
        binary=Path(tmp)/'probe'
        subprocess.run(['rustc','--edition=2024','-Dwarnings','-','-o',binary],input=src,check=True,text=True)
        payload=''.join(' '.join(map(repr,row))+'\n' for row in rows)
        output=subprocess.check_output([binary],input=payload,text=True)
    with localcontext() as ctx:
        ctx.prec=78
        floor=Decimal.from_float(1e-30)
        worst=Decimal(0)
        for value,row in zip(output.splitlines(),rows,strict=True):
            p=list(map(Decimal.from_float,row))
            h=-sum(v*max(v,floor).ln() for v in p)
            worst=max(worst,abs(h*(1<<64)-Decimal(value)))
        if worst>=32:
            raise ValueError("Q64 error limit exceeded")
        print(json.dumps(dict(rows=len(rows),decimal_digits=ctx.prec,
                              worst_grid_units=float(worst),worst_absolute=float(worst/(1<<64)))))


if __name__=='__main__':
    main()
