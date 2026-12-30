"""Optional pen changes after the original failed cross-format control.
No template lookup or optimizer. Existing vectors and reader are unchanged.
"""
import numpy as np
from PIL import Image,ImageDraw
import av_glyph_emit as original
TIPS={'elliptic':(10.25,7.75),'round':(9.25,9.25)}
def draw(h,n,version):
    wx,wy=TIPS[version];ratio=wx/wy
    im=Image.new('RGBA',(36*4,round(52*4*ratio)))
    p=ImageDraw.Draw(im);w=round(wx*4);r=w//2
    color=(29,37,52,255)
    for points in original.NUM[n]:
        z=[(round(x*4),round(y*4*ratio))for x,y in original.route(h,points)]
        p.line(z,fill=color,width=w,joint='curve')
        for x,y in z:
            p.ellipse((x-r,y-r,x+r,y+r),fill=color)
    return im.resize((36,52),Image.Resampling.LANCZOS)
class Pen(original.Wardrobe):
    def __init__(self,engine,style=0,tip='elliptic'):
        if tip not in TIPS:raise ValueError('nib')
        super().__init__(engine,style=style)
        self.numbers=[draw(engine,j,tip)for j in range(10)]
