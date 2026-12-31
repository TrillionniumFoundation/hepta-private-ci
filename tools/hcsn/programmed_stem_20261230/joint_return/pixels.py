"""Read fixed, controlled forms. Unknown glyphs and changes of layout are fatal."""
from hashlib import sha256
import time
import numpy as np
from apps import demand


def source_row(a,j):
    demand(a.shape==(640,880) and 0<=j<=18,'card layout')
    y=124+j*14
    return a[y:y+14,16:51].copy()


def result_row(a):
    demand(a.shape==(900,1280),'sheet layout')
    demand((a[125:139,35:89]==255).all(),'overflow')
    return a[125:139,90:122].copy()


def digest(view):
    return sha256(view.tobytes()).hexdigest()


class Decoder:
    def __init__(self,n,width,examples):
        self.w=width
        self.bank=[{} for _ in range(n)]
        for target,row in examples:
            demand(len(target)==n and row.shape==(14,width*n),'bad font sample')
            for j,c in enumerate(target):
                cols=self.crop(row,j)
                demand(cols not in self.bank[j] or self.bank[j][cols]==c,'font collision')
                self.bank[j][cols]=c

    def crop(self,row,j):
        # Calc's antialiasing touches the neighbouring eight-pixel cell.
        pad=int(self.w==8)
        return row[:,self.w*j+pad:self.w*(j+1)-pad].tobytes()

    def read(self,row):
        demand(row.shape==(14,self.w*len(self.bank)),'bounds')
        chars=[]
        for j,b in enumerate(self.bank):
            key=self.crop(row,j)
            demand(key in b,'unknown pixels')
            chars.append(b[key])
        return ''.join(chars)


def card_font(w):
    w.focus('edit')
    a=w.see('edit')
    read=Decoder(5,7,[(str(d)*5,source_row(a,d)) for d in range(10)])
    demand(read.read(source_row(a,10))=='60291','card calibration')
    return read


def stable(w):
    last=None
    for _ in range(20):
        time.sleep(.09)
        row=result_row(w.see('calc'))
        if last is not None and np.array_equal(last,row):
            return row
        last=row
    raise RuntimeError('unstable field')


def sheet_font(w):
    w.focus('calc')
    pairs=[]
    for d in ('1000',)+tuple(str(i)*4 for i in range(1,10)):
        w.cell(d)
        demand(w.copy()==d,'wrong calibration')
        pairs.append((d,stable(w)))
    read=Decoder(4,8,pairs)
    for test in ('2198','7056','4839'):
        w.cell(test)
        demand(w.copy()==test and read.read(stable(w))==test,'sheet calibration')
    return read
