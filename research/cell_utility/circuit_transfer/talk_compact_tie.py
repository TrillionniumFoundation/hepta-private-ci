"""Close mask ties can survive support restriction and flip after rounding."""
import numpy as np

from talk_compact import MASK, choices


def exercise():
    active = np.array([15,240])
    flips = {}
    for exp in range(18,51):
        gap = 2.**(-exp)
        s = np.array([[.5-gap,.5+gap]])
        wide = np.zeros((1,len(MASK)))
        wide[:,active] = s
        before = choices(s,active)
        complete = choices(wide,MASK)
        assert all(np.array_equal(u,v) for u,v in zip(complete,before))
        for name,mode in (("fp32",s.astype(np.float32)),("q24",np.rint(s*(1<<24))/(1<<24))):
            after = choices(mode,active)
            flips.setdefault(name,[]).append([int(a[0]!=b[0]) for a,b in zip(before,after)])
    return {key:np.sum(items,axis=0).tolist() for key,items in flips.items()}


if __name__=="__main__":
    print(exercise())
