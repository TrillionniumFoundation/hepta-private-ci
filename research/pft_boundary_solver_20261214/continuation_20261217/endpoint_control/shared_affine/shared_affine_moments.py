"""Exact merging of trusted-row moments for one shared affine endpoint map.

V2 preserves exact moment equations and mathematical decisions, while numerical
range failures are distinct from mathematical unreachability. Ordinary float
rounding remains; binary64 path outputs are not exact rational endpoints.

Complete IDs reject overlap. A contract string or digest does not authenticate
the external data or encoder. This is a reference, not a deployed protocol.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from endpoint_controls import (AffineScalarPath, AffineSharedPath,
                               NumericalRangeError, UnreachableEndpoints)


class InconsistentEndpoints(ValueError):
    pass


def _reference_float(value, label):
    """Keep exact reachability separate from a binary64 range restriction."""
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise NumericalRangeError(label + ' cannot be represented in binary64') from exc
    if not math.isfinite(result) or (value != 0 and result == 0):
        raise NumericalRangeError(label + ' is outside nonzero binary64 range')
    return result


@dataclass(frozen=True)
class EndpointMoments:
    contract: str
    sample_ids: tuple
    sx: Fraction
    sy: Fraction
    sxx: Fraction
    sxy: Fraction
    syy: Fraction

    @classmethod
    def from_rows(cls,contract,rows):
        if not isinstance(contract,str) or not contract:
            raise ValueError('a declared common coordinate contract is required')
        ids = set()
        sums = [Fraction(0) for _ in range(5)]
        for sample_id,x,y in rows:
            if not isinstance(sample_id,str) or not sample_id or sample_id in ids:
                raise ValueError('sample IDs must be nonempty and unique')
            ids.add(sample_id)
            x,y = Fraction(x),Fraction(y)
            for k,value in enumerate((x,y,x*x,x*y,y*y)):
                sums[k] += value
        if not ids:
            raise ValueError('a shard must contain at least one row')
        return cls(contract,tuple(sorted(ids)),*sums)

    @property
    def n(self):
        return len(self.sample_ids)

    def merge(self,other):
        if self.contract != other.contract:
            raise ValueError('coordinate contracts differ')
        if set(self.sample_ids)&set(other.sample_ids):
            raise ValueError('duplicate sample across shards')
        return EndpointMoments(self.contract,tuple(sorted(self.sample_ids+other.sample_ids)),
                               *(a+b for a,b in zip(self.numeric_moments(),other.numeric_moments())))

    def numeric_moments(self):
        return self.sx,self.sy,self.sxx,self.sxy,self.syy

    def digest(self):
        obj = {'domain':'hepta.reference.shared-affine-endpoint-moments.v1',
               'contract':self.contract,'sample_ids':self.sample_ids,
               'moments':[[v.numerator,v.denominator] for v in self.numeric_moments()]}
        raw = json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
        return hashlib.sha256(raw).hexdigest()

    def solve(self,horizon=1.0):
        n = self.n
        vx = n*self.sxx-self.sx*self.sx
        vy = n*self.syy-self.sy*self.sy
        cov = n*self.sxy-self.sx*self.sy
        if n<=0 or vx<0 or vy<0 or cov*cov>vx*vy:
            raise ValueError('invalid trusted-row moments')
        if vx == 0:
            if vy != 0:
                raise InconsistentEndpoints('one input has different requested outputs')
            x,y = self.sx/n,self.sy/n
            path = AffineScalarPath.from_endpoints(_reference_float(x,'initial endpoint'),
                                                   _reference_float(y,'final endpoint'),horizon)
            return SharedSolution(None,None,Fraction(0),self.digest(),path,'one_distinct_input')
        scale = cov/vx
        shift = (self.sy-scale*self.sx)/n
        residual = (self.syy-2*scale*self.sxy-2*shift*self.sy+scale*scale*self.sxx
                    +2*scale*shift*self.sx+n*shift*shift)
        if residual != 0:
            raise InconsistentEndpoints('no shared affine map fits all declared endpoints')
        if scale <= 0:
            raise UnreachableEndpoints('the shared scalar flow would have nonpositive scale')
        path = AffineSharedPath.from_flow(_reference_float(scale,'positive shared scale'),
                                          _reference_float(shift,'shared shift'),horizon)
        return SharedSolution(scale,shift,residual,self.digest(),path,'unique_shared_flow')


@dataclass(frozen=True)
class SharedSolution:
    exact_scale: Fraction | None
    exact_shift: Fraction | None
    exact_residual_sum_squares: Fraction
    moments_digest: str
    path: AffineScalarPath | AffineSharedPath
    constraint_case: str
