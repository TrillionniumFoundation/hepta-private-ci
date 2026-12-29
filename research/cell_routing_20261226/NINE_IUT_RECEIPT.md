# 单次抽样回执的精确字节

[封存摘要](nine_iut_receipt.json) 中的 anchor 自 8eed0360 起为 `539ef6931761d9d27891ae73b34ff0e88c5947b4a8edf585448d590428062405`。原运行目录的 receipt.json 与此值逐字节对应，现按原字节保存为 [nine_iut_exact.json](nine_iut_exact.json)。归档时经过 JavaScript 数字转换，封存摘要的 receipt.acquired_unix_ns 展示值比原始纳秒整数大 45。摘要中的 anchor、意图文件、抽样带长度和两个摘要均未受影响。复核按原件计算，不对展示对象重新编码求摘要。原摘要文件留存供比较。没有再次取样。

```sh
python3 -B - <<'PY'
from hashlib import sha256
from pathlib import Path
import json
x = json.loads(Path("nine_iut_receipt.json").read_bytes())
b = Path("nine_iut_exact.json").read_bytes()
assert sha256(b).hexdigest() == x["anchor"]
r = json.loads(b)
assert x["receipt"] == dict(r, acquired_unix_ns=r["acquired_unix_ns"]+45)
w = (json.dumps(x["intent"], sort_keys=True, separators=(",", ":"))+"\n").encode()
assert dict(bytes=len(w), sha256=sha256(w).hexdigest()) == r["frozen"]
PY
```
