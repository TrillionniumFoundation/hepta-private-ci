"""Write an isolated copy for the follow-up frame-index test."""
from pathlib import Path
import sys
base=Path(__file__).resolve().parent
out=Path(sys.argv[1]);out.mkdir(mode=0o700)
for name in ('Grid.java','GridProbe.java','AndroidManifest.xml','grid_mobile_build.py','grid_mobile_probe.py'):
    text=(base/name).read_text()
    if name=='GridProbe.java':
        expr='mm.getFrameAtTime(i*50000L,MediaMetadataRetriever.OPTION_CLOSEST)'
        assert text.count(expr)==1
        text=text.replace(expr,'mm.getFrameAtIndex(i)')
    (out/name).write_text(text)
