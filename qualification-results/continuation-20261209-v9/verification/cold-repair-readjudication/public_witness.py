"""Interpret the six public contracts, independently construct one observable witness."""
import ast
from dataclasses import dataclass
import re

@dataclass
class Witness:
    arguments: list
    expected: object
    canonical_source: str

def public_witness(spec):
    if spec.startswith("Compute "):
        a,b,lo,hi=map(int,re.fullmatch(r"Compute (-?\d+) times x plus (-?\d+), then clamp the result to \[(-?\d+), (-?\d+)\], including both bounds\.",spec).groups())
        x=-b/a
        expected=min(hi,max(lo,a*x+b))
        return Witness([x],expected,f"def solve(x):\n    return min({hi}, max({lo}, {a} * x + {b}))\n")
    if spec.startswith("Count entries"):
        lo,hi=map(int,re.findall(r"-?\d+",spec))
        return Witness([[lo,lo,hi]],2,f"def solve(xs):\n    return sum(1 for x in xs if {lo} <= x < {hi})\n")
    if spec.startswith("Return the first "):
        n,=map(int,re.findall(r"\d+",spec))
        xs=list(range(n+2,0,-1));xs.extend([xs[0],xs[-1]])
        return Witness([xs],xs[:n],f"def solve(xs):\n    result = []\n    for x in xs:\n        if x not in result:\n            result.append(x)\n    return result[:{n}]\n")
    if spec.startswith("Return the sums"):
        width,=map(int,re.findall(r"\d+",spec))
        xs=list(range(1,width+3));out=[sum(xs[i:i+width]) for i in range(3)]
        return Witness([xs],out,f"def solve(xs):\n    return [sum(xs[i:i+{width}]) for i in range(len(xs)-{width}+1)]\n")
    literals=re.findall(r"'[^']*'",spec)
    if len(literals)!=1:raise ValueError("Unknown public software contract")
    literal=ast.literal_eval(literals[0])
    if spec.startswith("Split text"):
        return Witness([literal.join(["  AB  ",""," ", "cDe "])],["ab","cde"],f"def solve(text):\n    return [s.strip().lower() for s in text.split({literal!r}) if s.strip()]\n")
    if spec.startswith("For each string"):
        return Witness([[literal*2+"q","x"+literal+"z","q"+literal]], [literal+"q","x"+literal+"z","q"+literal],
            f"def solve(items):\n    return [s[{len(literal)}:] if s.startswith({literal!r}) else s for s in items]\n")
    raise ValueError("Unknown public software contract")

def canonical(source):
    module=ast.parse(source)
    function,=module.body
    assert isinstance(function,ast.FunctionDef)
    if ast.get_docstring(function,clean=False) is not None:function.body.pop(0)
    return ast.dump(module,include_attributes=False)
