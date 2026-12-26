"""Exact upper envelope for bounded static-CVaR objective families.

Input ordinates must already bound every admissible policy's F_eta.
This verifies envelope arithmetic, not the provenance of those bounds.
"""
from fractions import Fraction as F


def envelope(grid, values, tail=F(1,20), risk=F(1,4)):
    grid,values=tuple(map(F,grid)),tuple(map(F,values))
    tail,risk=F(tail),F(risk)
    assert len(grid)==len(values)>=2 and 0<tail<1 and risk>0
    assert all(x<y for x,y in zip(grid,grid[1:]))
    a,b=risk*(1/tail-1),risk
    left,right=[],[None]*len(grid)
    running=None
    for eta,upper in zip(grid,values):
        q=upper-a*eta;running=q if running is None else min(running,q)
        left.append(running+a*eta)
    running=None
    for i in range(len(grid)-1,-1,-1):
        q=values[i]+b*grid[i];running=q if running is None else min(running,q)
        right[i]=running-b*grid[i]
    tightened=tuple(min(x,y) for x,y in zip(left,right))
    assert all(q<=u for q,u in zip(tightened,values))
    cells=[]
    for i,(u,v) in enumerate(zip(grid,grid[1:])):
        h,low,high=v-u,tightened[i],tightened[i+1]
        assert -b*h<=high-low<=a*h
        offset=(high-low+b*h)/(a+b)
        assert 0<=offset<=h
        peak=low+a*offset
        assert peak==high+b*(h-offset)
        cells.append({'lo_eta':u,'hi_eta':v,'upper':peak,
                      'peak_eta':u+offset,'next_midpoint':(u+v)/2})
    maximum=max(cell['upper'] for cell in cells)
    coarse=max(values)+risk*(1-tail)*max(v-u for u,v in zip(grid,grid[1:]))
    assert maximum<=coarse
    order=sorted(range(len(cells)),key=lambda i:(-cells[i]['upper'],cells[i]['lo_eta']))
    return {'upper':maximum,'coarse_grid_upper':coarse,'slope_up':a,'slope_down':b,
            'grid':grid,'input_upper':values,'tightened_upper':tightened,'cells':cells,
            'refinement_order':order,'supremum_concavity_required':False,
            'scope':'uniform over policies only if each input bound has that scope'}


def point_bound(result,eta):
    eta=F(eta);assert result['grid'][0]<=eta<=result['grid'][-1]
    a,b=result['slope_up'],result['slope_down']
    return min(upper+(a*(eta-knot) if eta>=knot else b*(knot-eta))
               for knot,upper in zip(result['grid'],result['input_upper']))
