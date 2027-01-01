"""Pure integer factorial contrasts; no data loading or automatic execution."""
from fractions import Fraction

CELLS=("E0_O0","E1_O0","E0_O1","E1_O1")

def contrast(correct, denominator):
    if type(denominator) is not int or denominator<=0:
        raise ValueError("positive fixed denominator")
    if set(correct)!=set(CELLS) or any(type(v) is not int or not 0<=v<=denominator
                                      for v in correct.values()):
        raise ValueError("four complete integer correct counts")
    q={k:Fraction(v,denominator) for k,v in correct.items()}
    d={"exposure_at_O0":q["E1_O0"]-q["E0_O0"],
       "exposure_at_O1":q["E1_O1"]-q["E0_O1"],
       "order_at_E0":q["E0_O1"]-q["E0_O0"],
       "order_at_E1":q["E1_O1"]-q["E1_O0"],
       "interaction":(q["E1_O1"]-q["E0_O1"])-(q["E1_O0"]-q["E0_O0"])}
    return {"cell_correct":dict(correct),"denominator":denominator,
            "contrasts":{k:{"numerator":v.numerator,"denominator":v.denominator}
                         for k,v in d.items()},
            "scope":"one fixed public session; no CI or test-selected winner",
            "primary_checkpoint":300}
