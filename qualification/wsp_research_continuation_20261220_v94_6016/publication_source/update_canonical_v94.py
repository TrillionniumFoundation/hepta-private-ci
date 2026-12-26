"""Add current V94 findings while retaining the exact historical V93 report."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
NAME = 'Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
source = HERE.parent / 'root_wsp_v93_continuation/publication_document' / NAME
raw = source.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '752e0b9fef02d50f9824a54a3e207727ce1fab42a0a8350a7a301b562c2e1a87'
title, rest = raw.decode().split('\n', 1)
rest = rest.replace('## V93：实际新增结果与当前判断', '## V93 历史结果与当时判断（当前状态见 V94）', 1)
out = HERE / 'publication_document'
out.mkdir(exist_ok=True)
text = title + '\n\n' + (HERE/'V94_DELTA_ZH.md').read_text() + '\n' + rest.lstrip()
path = out / NAME
with path.open('x') as stream:
    stream.write(text)
print({'bytes':path.stat().st_size,'path':str(path)})
