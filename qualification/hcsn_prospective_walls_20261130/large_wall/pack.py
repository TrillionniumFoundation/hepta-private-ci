"""Bundle exactly the declared experiment and both immutable small JSON bindings."""
from pathlib import Path
import json
root=Path(__file__).resolve().parent
src=(root/'study.py').read_text()
tail=src.index("if __name__=='__main__':")
src=src[:tail].replace("ROOT=Path(__file__).resolve().parent","ROOT=Path.cwd()")+"study("+repr(json.loads((root/'tables.json').read_text()))+", "+repr(json.loads((root/'manifest.json').read_text()))+")\n"
(root/'cloud_gpu.py').write_text(src)
