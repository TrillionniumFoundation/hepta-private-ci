"""Select the additional, separately generated native bank for the coefficient sweep."""
from pathlib import Path
import sys
src=Path(__file__).with_name('alpha.py').read_text()
src=src.replace("['experiments','refine','timing']","['native']").replace("assert len(detail)==83","assert len(detail)==2").replace("'alpha_summary.json'","'native_summary.json'")
src=src.replace("a=np.load(io.BytesIO(buf));","assert hashlib.sha256((root/'native.npz').read_bytes()).hexdigest()=='4b3d2663fa9230b29595a25d2499f9200ef52f01bd4861d4b2a56d7451095c59'\na=np.load(io.BytesIO(buf));")
src+="\nimport base64,zlib\nprint('BUNDLE',hashlib.sha256(encoded).hexdigest(),base64.b64encode(zlib.compress(encoded,9)).decode())\n"
compile(src,'native','exec')
Path(sys.argv[1]).write_text(src)
