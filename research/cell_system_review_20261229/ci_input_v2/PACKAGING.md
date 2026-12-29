# ci_input_v2 无损发布包装与恢复索引

本次仅新增 `PACKAGING.json`、本文和两份 `.json.gz`。候选源码、两份 raw JSON、原 `README.md`、`EVIDENCE_MANIFEST.json` 及全部原执行记录保持冻结；没有重跑测试、数值资格或训练，没有 fmt、commit、push，也没有新增源码脚本。

两份 gzip 直接压缩 raw 文件的原始字节，没有解析或重新序列化 JSON。使用 gzip level 9、`mtime=0`、空 embedded filename；生成环境为 Python 3.12.16、zlib 1.4。已从磁盘读回 gzip 并核验解压字节与原文件完全相同，同时核对解压长度和 SHA256。

## 发布与恢复映射

下表所有路径相对于本 `ci_input_v2` 目录。机器可读的完整恢复索引为 [PACKAGING.json](PACKAGING.json)。

| 原始路径 | 发布包装路径 | raw 字节数 | gzip 字节数 | 分片 |
| --- | --- | ---: | ---: | --- |
| `attempts/002-renewal-risk-only/results/SUMMARY.json` | `attempts/002-renewal-risk-only/results/SUMMARY.json.gz` | 1084421 | 82103 | 无，单一 gzip |
| `attempts/002-renewal-risk-only/results/renewal_risk.json` | `attempts/002-renewal-risk-only/results/renewal_risk.json.gz` | 830873 | 77519 | 无，单一 gzip |

本轮采用 root 指定的 **480000 字节发布分片约定**，两份 gzip 均小于该值，无需分片。这是本次发布约定，不是对工具大小限制的断言。前述 100 KiB 仅为已撤回的保守建议，不作为本包装的门限或工具能力事实。

发布时，在工件选择中用两份 gzip 分别替代两份大 raw JSON，其余原工件逐字节保留，并加入 `PACKAGING.json` 与本文。本地 raw 不删除。原 manifest 继续描述恢复后的原文件集合；它不改写为 gzip 身份，也不增加压缩文件条目。发布副本中的原 README 链接、原 manifest 核验及读取 raw 的操作，可在按下述命令恢复后使用。

### 原始字节 SHA256

```text
1192de2cb5fb617c56d009d5483bb0e1a7108fe3d9d036ca5d5f8841791c8171  attempts/002-renewal-risk-only/results/SUMMARY.json
18d9f5af058e916b54b6cae1b9bb761f8991e7f093e21a24a3e575f658ed0f07  attempts/002-renewal-risk-only/results/renewal_risk.json
```

### gzip SHA256

```text
2de47a80c832a998443db3478264417a163c9953d1c96bef34114fe5ead5f49a  attempts/002-renewal-risk-only/results/SUMMARY.json.gz
343651ca3b0aa0406563c351abe546a90e0c055b11ddaa7500ca0c90f74c047b  attempts/002-renewal-risk-only/results/renewal_risk.json.gz
```

## 恢复并核验命令

在发布副本的 `research/cell_system_review_20261229/ci_input_v2` 目录中执行以下命令。它先核验 gzip 身份，再解压并核验 raw 身份；若 raw 已存在，仅校验而不覆盖。最后按未修改的原 manifest 复核全部 16 个原工件。命令只处理文件字节，不导入或运行任何研究模型，也不生成新的资格记录。

```bash
python3 -B - <<'PY'
from pathlib import Path
import gzip
import hashlib
import json

base = Path.cwd()
index = json.loads((base / "PACKAGING.json").read_text())
for entry in index["artifacts"]:
    packed = entry["gzip"]
    stored = (base / packed["path"]).read_bytes()
    assert len(stored) == packed["bytes"], packed["path"]
    assert hashlib.sha256(stored).hexdigest() == packed["sha256"], packed["path"]
    assert int.from_bytes(stored[4:8], "little") == packed["mtime"] == 0
    raw = entry["raw"]
    decoded = gzip.decompress(stored)
    assert len(decoded) == raw["bytes"], raw["path"]
    assert hashlib.sha256(decoded).hexdigest() == raw["sha256"], raw["path"]
    destination = base / raw["path"]
    if destination.exists():
        assert destination.read_bytes() == decoded, raw["path"]
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(decoded)
    print("raw verified:", raw["path"], raw["bytes"], raw["sha256"])

original = index["original_evidence_manifest"]
manifest_bytes = (base / original["path"]).read_bytes()
assert len(manifest_bytes) == original["bytes"]
assert hashlib.sha256(manifest_bytes).hexdigest() == original["sha256"]
manifest = json.loads(manifest_bytes)
for relative, expected in manifest["entries"].items():
    data = (base / relative).read_bytes()
    assert len(data) == expected["bytes"], relative
    assert hashlib.sha256(data).hexdigest() == expected["sha256"], relative
print("original manifest verified:", len(manifest["entries"]), "entries")
PY
```

## 保持冻结的原身份

| 原文件 | SHA256 |
| --- | --- |
| `README.md` | `371348d904d558f0fc908b7fd1ab7e05fdcd4550c81a97aed17ca7a30fd951a5` |
| `EVIDENCE_MANIFEST.json` | `ce32ae1a4660dcd7b71a1a78615d707d81a0e86ddce7d36574d976cf116595cd` |
| `SOURCE_FREEZE.json` | `0ba7afc5f86836579427bf50195ed61f0b0a0c6e92dc72a2117fd3f975e80041` |

包装前后已核对原 manifest 的全部 16 个工件及其自身、四个候选源码文件均保持原字节身份。两份 gzip 是原执行产物的运输表示，不是新执行结果；原来的 attempt 编号、1550 检查数及执行范围均保持原记录含义。
