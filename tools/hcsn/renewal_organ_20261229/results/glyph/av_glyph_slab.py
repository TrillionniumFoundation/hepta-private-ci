"""A second development change: two hand-drawn slab numerals, no font data."""
from PIL import Image
import av_glyph_pen as pen
import av_glyph_emit as original
class Slab(pen.Pen):
    def __init__(self,engine,style=0):
        super().__init__(engine,style=style)
        for n in (1,4):
            art=original.Surface(engine,(36,52))
            color=(29,37,52,255)
            if n==1:
                # Broad foot, fixed stem and flat flag.
                art.path([(6,8),(12,7,17,5),(22,5),(22,39),(30,39),(30,46),
                          (5,46),(5,39),(13,39),(13,14),(6,16)],color)
            else:
                # Diagonal and vertical share a crossbar, with open counter.
                art.path([(17,5),(28,5),(28,30),(34,30),(34,37),(28,37),(28,46),
                          (19,46),(19,37),(2,37),(2,29),(10,16,17,5)],color)
                art.path([(19,14),(9,30),(19,30)],original.CUT)
            self.numbers[n]=art.art.resize((36,52),Image.Resampling.LANCZOS)
