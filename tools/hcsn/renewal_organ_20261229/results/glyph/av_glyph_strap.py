"""One isolated garment edit. Default entry point unchanged."""
import av_glyph_emit as g
from av_glyph_slab import Slab
class Strap(Slab):
    def __init__(self,engine):
        super().__init__(engine)
        sandal=g.Surface(engine)
        # Flat footbed, thicker leather heel strap and two-part arch.
        sandal.path([(7,66),(9,62,21,63),(85,63),(94,63,95,71),
           (95,80,84,80),(14,80),(3,79,7,66)],g.INK)
        sandal.path([(13,65),(17,32),(25,28,33,36),(40,46,44,64)],g.INK,10.25)
        sandal.path([(55,65),(55,44,69,44),(83,44,84,65)],g.INK,10.75)
        sandal.path([(15,74),(86,74)],g.STITCH,2.6)
        sandal.path([(19,38),(26,40)],g.STITCH,2)
        self.items[5]=sandal.art
