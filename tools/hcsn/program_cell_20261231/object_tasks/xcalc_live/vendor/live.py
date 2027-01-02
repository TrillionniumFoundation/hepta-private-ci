"""Local mouse events and image observation restricted to the temporary calculator."""
from observe import *
import ctypes as ct
from contextlib import contextmanager

V=ct.c_void_p
I=ct.c_int
U=ct.c_uint
W=ct.c_ulong


def sig(lib,name,restype,*args):
    m=getattr(lib,name)
    m.restype=restype
    m.argtypes=args
    return m


class Live(Pilot):
    def __init__(self,proc):
        super().__init__(proc)
        lib=ct.CDLL("libX11.so.6")
        test=ct.CDLL("libXtst.so.6")
        self.d=sig(lib,"XOpenDisplay",V,ct.c_char_p)(os.environ["DISPLAY"].encode())
        check(self.d,"private X connection")
        self.close_display=sig(lib,"XCloseDisplay",I,V)
        self.root=sig(lib,"XDefaultRootWindow",W,V)(self.d)
        self.sync=sig(lib,"XSync",I,V,I)
        self.where=sig(lib,"XTranslateCoordinates",I,V,W,W,I,I,V,V,V)
        self.motion=sig(test,"XTestFakeMotionEvent",I,V,I,I,I,W)
        self.button=sig(test,"XTestFakeButtonEvent",I,V,U,I,W)
        self.image=sig(lib,"XGetImage",V,V,W,I,I,U,U,W,I)
        self.pixel=sig(lib,"XGetPixel",W,V,I,I)
        self.destroy=sig(lib,"XDestroyImage",I,V)
        self.windows={v[1] for v in self.keys.values()}|{self.lcd[1]}
        self.reads=0

    def close(self):
        if self.d:
            self.close_display(self.d)
            self.d=None

    def check_point(self,w):
        private()
        check(self.proc.poll() is None and self.d,"process")
        check(w==self.lcd or w in self.keys.values(),"button scope")
        x,y=point(w)
        check(0<=x<960 and 0<=y<760,"scratch screen")
        current=self.root
        for depth in range(7):
            a=I()
            b=I()
            child=W()
            ok=self.where(self.d,self.root,current,x,y,ct.byref(a),ct.byref(b),ct.byref(child))
            check(ok,"window translation")
            if depth==0:
                check(child.value==self.window[1],"application identity")
            if not child.value:
                check(current==w[1] and current in self.windows and
                      0<=a.value<w[2] and 0<=b.value<w[3],"binding")
                return x,y
            current=child.value
        raise ValueError("unexpected widget depth")

    def click(self,w):
        x,y=self.check_point(w)
        check(self.motion(self.d,0,x,y,0),"motion")
        check(self.button(self.d,1,1,0),"press")
        check(self.button(self.d,1,0,0),"release")
        self.sync(self.d,0)
        self.presses+=1
        time.sleep(.012)

    def capture(self):
        self.check_point(self.lcd)
        w,h=self.lcd[2:4]
        check(50<w<500 and 8<h<64,"LCD region")
        im=self.image(self.d,self.lcd[1],0,0,w,h,W(-1),2)
        check(im,"LCD image")
        try:
            grid=[[self.pixel(im,x,y) for x in range(w)] for y in range(h)]
        finally:
            self.destroy(im)
        self.reads+=1
        colors=Counter(v for r in grid for v in r)
        check(len(colors)==2,"binary LCD")
        bg=colors.most_common()[0][0]
        return tuple(tuple(int(v!=bg) for v in r) for r in grid)


@contextmanager
def session(x=40,y=50,geometry=""):
    with application(x,y,geometry) as proc:
        p=Live(proc)
        try:
            yield p
        finally:
            p.close()


def visible(grid):
    ink=[x for x in range(len(grid[0])) if any(row[x] for row in grid)]
    check(ink,"empty screen")
    return min(ink),max(ink),["".join("#" if v else "." for v in row[min(ink):max(ink)+1]) for row in grid]


def explore():
    out=[]
    for x,y,dim in ((40,50,""),(270,130,"300x500")):
        a=time.monotonic()
        with session(x,y,dim) as p:
            for k in ("AC","1","2","3","-","4","5","6","=","AC"):
                p.press(k)
                raw=p.capture()
                text=p.selection()
                out.append((dim,k,text,visible(raw)))
            out.append((time.monotonic()-a,p.window[2:4],p.lcd[2:4]))
    return out
