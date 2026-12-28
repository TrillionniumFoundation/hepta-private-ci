"""Prepend the fixed V95 increment and retain V94 history."""
from pathlib import Path
import hashlib

HERE = Path(__file__).resolve().parent
NAME = 'Hepta_Weight_Space_Programming_Research_20261218_ZH.md'
old = HERE.parent / 'root_wsp_v94_continuation/publication_document' / NAME
raw = old.read_bytes()
assert len(raw) == 82224
assert hashlib.sha256(raw).hexdigest() == '4236d072a4c47a9ef143e025850a76d3d0c38824e20ce429ca78a926aed1f62e'
title, rest = raw.decode('utf-8').split('\n', 1)
heading = '## V94：共享 Belief 权重实现、原生范数检查与 NDU 搜索收缩'
assert rest.count(heading) == 1
rest = rest.replace(heading, '## V94 历史结果与当时判断（当前状态见 V95）', 1)
parts = [(HERE / name).read_text() for name in
         ('V95_DELTA_ZH.md', 'V95_RUNTIME_AND_VALIDATION_ZH.md', 'V95_STATUS_CLOSEOUT_ZH.md')]
text = title + '\n\n' + '\n'.join(parts) + '\n' + rest.lstrip()
path = HERE / 'publication_document' / NAME
with path.open('x') as stream:
    stream.write(text)
print({'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
