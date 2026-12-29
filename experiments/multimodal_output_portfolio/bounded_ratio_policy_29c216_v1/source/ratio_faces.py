"""Finite exact faces of a simplex with a common within-row ratio cap."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations
from exact_policy_lp import rational

MAX_PRIMAL_SYSTEMS=113560
MAX_DUAL_SYSTEMS=12870

@dataclass(frozen=True)
class Face:
    base:tuple
    directions:tuple
    high:tuple
    low:tuple
    middle:tuple
    full:bool=False

def ratios_admitted(ratios,rows):
    if type(ratios) is not tuple or len(ratios)!=rows:
        raise ValueError('One exact ratio per context')
    result=tuple(rational(x) for x in ratios)
    if any(x<1 or x>65536 for x in result):
        raise ValueError('This finite profile requires 1 <= ratio <= 65536')
    return result

def row_faces(k,ratio):
    """Every relative face exactly once, including the full polytope."""
    if type(k) is not int or not 1<=k<=5:
        raise ValueError('One to five row actions')
    ratio=ratios_admitted((ratio,),1)[0]
    if k==1 or ratio==1:
        return (Face((F(1,k),)*k,(),(),(),(),True),)
    last=k-1
    faces=[Face(tuple(F(int(a==last)) for a in range(k)),
        tuple(tuple(F(int(a==j)-int(a==last)) for a in range(k)) for j in range(last)),
        (),(),tuple(range(k)),True)]
    indices=tuple(range(k))
    for nh in range(1,k):
        for high in combinations(indices,nh):
            rest=tuple(a for a in indices if a not in high)
            for nl in range(1,len(rest)+1):
                for low in combinations(rest,nl):
                    middle=tuple(a for a in rest if a not in low)
                    z=ratio*len(high)+len(low)
                    base=tuple(ratio/z if a in high else F(1)/z if a in low else F() for a in indices)
                    directions=[]
                    for j in middle:
                        directions.append(tuple(F(int(a==j)) if a in middle else -base[a] for a in indices))
                    faces.append(Face(base,tuple(directions),high,low,middle,False))
    return tuple(faces)

def face_record(face):
    return {'high':face.high,'low':face.low,'middle':face.middle,'full':face.full,
            'dimension':len(face.directions)}
