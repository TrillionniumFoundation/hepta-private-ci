"""Direct small signed readout from persistent topology and cap direction."""
import numpy as np
from front import NONE,isolate,pick,classes
from patch import Patch,vectors
Q=1<<24

# Columns are the ten digit addresses, row values are in score units /1000.
WHY=('two_counters','large_counter','upper_counter','lower_counter','open',
     'left_cap','right_cap','right_post','midbar')
MAP=np.array([
  [ 15, -20, -15, -20, -20, -20, -10, -20, 115, -10],
  [110, -25, -15, -20, -15, -20,  10, -20,   0,  10],
  [  0, -20,  -5, -10,  12, -15, -20, -10,  10,  70],
  [  0, -20, -10, -10, -40,   0,  80, -10,  10, -20],
  [-45,   8,  10,   8,  20,  10, -18,   8, -30, -12],
  [  0,   0, -15, -18,   0,  33,   4,   0,   0,  -8],
  [  0,   0,  12,  15,   0, -28,  -8,   0,   0,   5],
  [  0,  12,   0,   0,   3,   0,   0,   0,   0,   0],
  [  0, -15,   0,   0,  35,   0,   0,   0,   0,  -4],
],float)
WEIGHTS=np.rint(MAP*Q/1000).astype('<i4')


def holes(mask):
    # Foreground is 8-connected, enclosed background components 4-connected.
    h,w=mask.shape
    rest=set(map(tuple,np.argwhere(~mask)))
    found=[]
    while rest:
        todo=[rest.pop()]
        count=total=0
        interior=True
        while todo:
            i,j=todo.pop()
            interior &= (0<i<h-1 and 0<j<w-1)
            count+=1
            total+=i+.5
            for point in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
                if point in rest:
                    rest.remove(point)
                    todo.append(point)
        if interior and count>=3:
            found.append((count/(h*w),total/count/h))
    return sorted(found,reverse=True)


def attributes(m):
    attrs=np.zeros(len(WHY),int)
    for t in (.28,.46,.64):
        gaps=holes(m>t)
        if len(gaps)>1:
            attrs[0]+=1
        elif not gaps:
            attrs[4]+=1
        else:
            area,level=gaps[0]
            if area>=.125 and .32<level<.68:
                attrs[1]+=1
            elif level<.47:
                attrs[2]+=1
            elif level>.53:
                attrs[3]+=1
    # Reconstruct normalized coordinates from each input crop alone.
    h,w=m.shape
    if h<8 or w<6:
        return attrs
    cap=m[round(.18*h):round(.4*h)]
    horizontal=cap[:,:w//2].mean()-cap[:,(w+1)//2:].mean()
    attrs[5]=3*int(horizontal>.12)
    attrs[6]=3*int(horizontal<-.12)
    tail=m[round(.76*h):]
    attrs[7]=3*int(tail[:,(w+1)//2:].mean()-tail[:,:w//2].mean()>.38)
    middle=m[round(.50*h):round(.77*h)]
    attrs[8]=3*int(middle.mean(1).max()>.82 and tail.mean()<.52)
    return attrs


def attach(x):
    # Integer votes in thirds, multiplied by signed Q24 coefficients.
    return np.vstack([attributes(m) for m in x]).astype('i8')@WEIGHTS/(3*Q)


class Layer(Patch):
    def predict(self,images):
        samples=[isolate(x) for x in images]
        marks=[m for m in samples if m is not None]
        result=super().predict(images)
        if not marks:
            result.update({k:[NONE]*len(images) for k in ('signed','plain','wrong')})
            return result
        u,v=vectors(marks)
        mixed=(self.union,self.labels) if self.active else (self.base.bank,self.base.labels)
        a=classes(u,*mixed)
        b=classes(v,self.raw,self.ids)
        d=attach(marks) if self.active else np.zeros_like(a)
        for name,s in zip(('signed','plain','wrong'),(a+d,b+d,a-d)):
            it=iter(pick(s))
            result[name]=[NONE if m is None else next(it) for m in samples]
        return result
