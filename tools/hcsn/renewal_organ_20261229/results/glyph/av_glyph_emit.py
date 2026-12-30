"""Directly specified vector garments, pen numerals, tally and HIA time controls.
No image examples, fonts, stored rasters, calibrator or evaluator are imported.
"""
import io
from PIL import Image, ImageDraw
Q,S=1<<24,1<<38
PX=Q//128
ZERO=(0,)*20
KEEP=(.78,.75,.78,.72)
INK=(24,72,114,255)
STITCH=(196,236,240,255)
CUT=(0,0,0,0)
STYLES=(((24,72,114,255),(196,236,240,255),1,0),
        ((47,42,130,255),(238,232,255,255),.92,3))
# Quadratic strokes follow distinct pen movements, independent of system fonts.
# (x,y) ends a line and (cx,cy,x,y) adds a quadratic curve.
NUM=(
 (((17,4),(30,4,30,25),(30,46,17,46),(4,46,4,25),(4,4,17,4)),),
 (((8,12),(18,5),(18,45)),((8,45),(28,45))),
 (((5,14),(5,4,18,4),(30,4,29,15),(29,21,21,28),(5,44),(30,44)),),
 (((6,8),(11,4,17,4),(28,4,28,14),(28,24,16,24),(28,23,29,34),(29,46,17,46),(8,46,5,42)),((15,24),(20,24))),
 (((23,45),(23,5),(21,5),(4,31),(31,31)),),
 (((28,6),(8,6),(7,23),(12,20,18,20),(29,21,29,33),(29,46,16,46),(10,46,5,42)),),
 (((26,6),(8,1,6,24),(4,46,17,46),(29,46,29,33),(29,21,17,21),(10,21,6,28)),),
 (((4,6),(30,6),(20,22,13,45)),),
 (((17,24),(5,22,6,13),(6,4,17,4),(28,4,28,13),(29,22,17,24),(4,26,4,35),(4,46,17,46),(30,46,30,35),(30,26,17,24)),),
 (((7,44),(27,50,28,26),(30,4,17,4),(5,4,5,17),(5,29,17,29),(24,29,28,21)),))

def row(engine,x,rules,carry=ZERO):
    x=list(x)+[0]*(32-len(x))
    coeff=tuple(rules)+((0,0,0,0,0),)*(20-len(rules))
    y,res=engine.step(x,coeff,carry)
    for j,(a,b,u,v,w)in enumerate(coeff):
        if (y[j],res[j])!=divmod(u*x[a]+v*x[b]+w*Q+carry[j],S):
            raise ArithmeticError('fixed point identity')
    return y,res

def curve(h,a,b,c):
    # De Casteljau in parallel over eight distinct positive dyadic times.
    # HIA's 20 rows carry four x,y pairs per pass through the first level.
    x=[v*PX for pt in (a,b,c)for v in pt]
    out=[]
    for offset in (1,5):
        first=[];second=[]
        for j in range(4):
            t=S*(offset+j)//8
            for k in range(4):first.append((k,k+2,S-t,t,0))
            for k in (4*j,4*j+1):second.append((k,k+2,S-t,t,0))
        p,remainder=row(h,x,first)
        z,r=row(h,p,second)
        if any(remainder)or any(r):raise ArithmeticError('dyadic curve')
        out.extend((z[j]/PX,z[j+1]/PX)for j in range(0,8,2))
    return out
def route(h,steps):
    point=steps[0];out=[point]
    for t in steps[1:]:
        if len(t)==2:out.append(t)
        elif len(t)==4:out.extend(curve(h,point,t[:2],t[2:]))
        else:raise ValueError('pen')
        point=t[-2:]
    return out

class Surface:
    def __init__(self,h,size=(100,100)):
        self.engine=h
        self.art=Image.new('RGBA',tuple(4*x for x in size))
        self.pen=ImageDraw.Draw(self.art)
    def path(self,t,color,width=None):
        pts=[(round(4*x),round(4*y))for x,y in route(self.engine,t)]
        if width is None:self.pen.polygon(pts,fill=color)
        else:
            self.pen.line(pts,fill=color,width=round(4*width),joint='curve')
            r=round(2*width)
            for x,y in (pts[0],pts[-1]):
                self.pen.ellipse((x-r,y-r,x+r,y+r),fill=color)
    def circle(self,x,y,r,color):
        self.pen.ellipse(tuple(round(z*4)for z in (x-r,y-r,x+r,y+r)),fill=color)
def flip(t):return [tuple((100-x if j%2==0 else x)for j,x in enumerate(p))for p in t]
def garment(engine,c,style):
    surface=Surface(engine)
    face,light,ratio,shift=STYLES[style]
    def silk(u):surface.path(u,face)
    def thread(u,w=2.7):surface.path(u,light,w)
    def hole(u):surface.path(u,CUT)
    if c in (0,2,4,6):
        # A torso, two articulated sleeves and one of two necklines.
        silk([(25,15),(32,11,41,9),(59,9),(72,12,75,15),
              (70,36),(74,88),(50,94,26,88),(30,36)])
        if c in (0,6):
            sleeve=[(27,14),(17,18,3,35),(17,48),(32,34),(36,18)]
            cuff=[(9,35),(17,42)]
        else:
            sleeve=[(28,14),(16,16,13,29),(3,76),(18,80),(31,39),(39,22)]
            cuff=[(9,70),(17,73)]
        for shape in (sleeve,flip(sleeve)):silk(shape)
        for mark in (cuff,flip(cuff)):thread(mark,2)
        if c in (0,2):
            hole([(37,6),(40,21,50,21),(60,21,63,6)])
            thread([(36,11),(50,40,64,11)],3)
            thread([(33,83),(50,86,67,83)],3)
            if c==2:
                for x in range(33,68,5):thread([(x,86),(x,89)],1.25)
        else:
            hole([(37,6),(50,34 if c==6 else 42),(63,6)])
            thread([(50,27),(50,87)],4.4)
            for lapel in ([(36,13),(30,30),(42,26),(48,35)],[(64,13),(70,30),(58,26),(52,35)]):
                thread(lapel)
            for y in range(43,82,12):surface.circle(45,y,1.6,light)
            if c==4:
                thread([(31,55),(69,55)],4)
                thread([(34,73),(40,67)]);thread([(60,67),(66,73)])
            else:thread([(56,40),(66,40),(65,50),(61,53),(56,50),(56,40)],1.7)
    elif c==1:
        silk([(29,5),(71,5),(78,91),(58,94),(50,41),(42,94),(22,91)])
        thread([(32,13),(68,13)]);thread([(50,14),(48,30)],2)
        for v in ([(31,28),(40,18)],[(69,28),(60,18)]):thread(v,2.5)
    elif c==3:
        silk([(33,7),(42,7),(50,31,58,7),(67,7),(69,23,61,40),
             (78,78,91,86),(50,99,9,86),(22,78,39,40),(31,23)])
        thread([(40,41),(60,41)],4);thread([(24,83),(50,90,76,83)],2.5)
        for x in (35,65):thread([(x,79),(43 if x==35 else 57,53)],1.7)
    elif c==5:
        silk([(5,64),(24,67,89,63),(99,67,90,78),(14,82),(3,81,5,64)])
        surface.path([(13,66),(16,30),(26,28),(40,37,43,63)],face,8.5)
        surface.path([(55,66),(66,19,88,63)],face,9)
        thread([(14,74),(86,71)],2.3);thread([(18,38),(26,40)],2.8)
    elif c==7:
        silk([(6,40),(21,54,35,43),(42,31),(56,51,74,56),(93,58,96,70),
              (94,80),(16,81),(4,80,6,69)])
        thread([(12,71),(84,72,90,68)],3.4)
        for x,y in ((42,48),(49,53),(56,58)):thread([(x,y),(x-7,y+6)],2.4)
    elif c==8:
        surface.path([(31,35),(31,5,50,8),(70,7,70,35)],face,8)
        silk([(18,32),(82,32),(89,77),(90,91,78,91),
              (22,91),(10,91,11,77)])
        thread([(21,45),(50,66),(79,45)],2.8)
        surface.circle(50,64,5.4,light)
    elif c==9:
        silk([(10,10),(46,10),(46,39,56,47),(73,54,83,57),(97,61,94,79),
              (55,79),(35,70),(32,87),(10,87)])
        thread([(14,21),(41,21)],3);thread([(23,27),(23,60),(30,60)])
        thread([(49,68),(69,76,87,70)],2.6)
    else:raise ValueError('garment')
    if ratio!=1:
        w=round(400*ratio)
        im=Image.new('RGBA',(400,400))
        im.alpha_composite(surface.art.resize((w,400),Image.Resampling.LANCZOS),((400-w)//2,0))
        return im
    return surface.art

def number(engine,n):
    sheet=Surface(engine,(36,52))
    for stroke in NUM[n]:sheet.path(stroke,(29,37,52,255),6.15)
    return sheet.art.resize((36,52),Image.Resampling.LANCZOS)

class Wardrobe:
    def __init__(self,engine,style=0):
        if type(style)!=int or style not in (0,1):raise ValueError('variant')
        self.h=engine;self.style=style
        self.items=[garment(engine,j,style)for j in range(10)]
        self.numbers=[number(engine,j)for j in range(10)]
    def states(self,n):
        x=[40*PX,49*PX,53*PX,0]
        target=[(65+STYLES[self.style][3])*PX,64*PX,99*PX,n*PX]
        k=[round(s*S)for s in KEEP]
        rules=[(i,i+4,S-k[i],k[i],0)for i in range(4)]
        rem=ZERO
        for frame in range(24):
            if frame:
                z,rem=row(self.h,target+x,rules,rem)
                x=list(z[:4])
            yield tuple((y+PX//2)//PX for y in x)
    def render(self,c,state):
        x,y,w,num=state
        board=Image.new('RGB',(256,144),(247,244,237))
        d=ImageDraw.Draw(board)
        d.rounded_rectangle((5,7,125,136),18,fill=(218,237,248))
        d.rounded_rectangle((131,7,250,136),18,fill=(248,230,213))
        d.rounded_rectangle((34,122,96,126),2,fill=(174,208,228))
        d.line([(148,67),(233,67)],fill=(224,200,177),width=1)
        tile=self.items[c].resize((w,w),Image.Resampling.LANCZOS)
        board.paste(tile,(x-w//2,y-w//2),tile)
        digit=self.numbers[num]
        board.paste(digit,(173,12),digit)
        for i in range(9):
            xx=164+27*(i%3);yy=79+19*(i//3)
            color=(207,76,26) if i<num else (230,205,176)
            d.ellipse((xx-7,yy-7,xx+7,yy+7),fill=color)
        return board
    def make(self,c,n,clip=False):
        if not all(type(x)==int and x in range(10)for x in (c,n)):raise ValueError('two digits')
        path=list(self.states(n))
        if path[-1][3]!=n:raise ArithmeticError('unsettled')
        return [self.render(c,z)for z in path] if clip else self.render(c,path[-1])
    def png(self,c,n):
        f=io.BytesIO();self.make(c,n).save(f,'PNG');return f.getvalue()
