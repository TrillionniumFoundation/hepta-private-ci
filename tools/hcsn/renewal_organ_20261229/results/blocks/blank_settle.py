"""Bounded landing proposals for a synthetic, contact-only numerical comparison."""
from blank_path import transport,UNIT
import math
def bounded(row,cmd):
    """Return a contact transport record and the unrounded-height proposal it used.
    Width in Q7 codes is .1 edge (margin correction) + one code (readout).
    No retargeting of source or level. Refuse all other uncorrectable cases.
    """
    old=transport(row,cmd,'contact')
    if old['accepted']or old['reason']not in ('end_overlap','path'):
        return old,cmd
    s=row['side'];k=math.floor((.1*s+UNIT)/UNIT)
    i,x,y,z=cmd
    if x/UNIT!=round(x/UNIT)or z/UNIT!=round(z/UNIT):return old,cmd
    candidates=sorted((a*a+b*b,a,b)for a in range(-k,k+1)for b in range(-k,k+1)if a or b)
    for _,a,b in candidates:
        proposal=[i,x+a*UNIT,y,z+b*UNIT]
        r=transport(row,proposal,'contact')
        if r['accepted']:return r,proposal
    return old,cmd
