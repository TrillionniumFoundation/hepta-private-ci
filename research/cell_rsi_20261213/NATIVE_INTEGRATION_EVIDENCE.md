# 原生 Cell 接入审查证据包

## 内容与固定基线

审查对象：`TrillionniumFoundation/hepta-private-ci`，固定提交 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`。

- [NATIVE_INTEGRATION_SLICE.md](NATIVE_INTEGRATION_SLICE.md)：架构与实际调用链报告，正文保持原始字节，仅删除 EOF 多余的一个换行。
- [NATIVE_INTEGRATION_SOURCE_SEARCH.json](NATIVE_INTEGRATION_SOURCE_SEARCH.json)：阅读范围、固定 git blob/源码摘要、限制及 16 次查询的精确命令。
- `native-integration-source/*.txt`：16 份原始查询输出，保持原始字节；目录名称与报告里的引用一致。
- `NATIVE_INTEGRATION_SHA256SUMS`：上述 19 份内容文件的逐文件 SHA-256；不包含该校验表自身。

不重复打包约 964 KB 的 Git 源码。清单中的 51 个源码条目可通过固定提交和 `files` 的仓库路径重新取得；`git_blob` 和 `sha256` 用于验证取回结果。37 个文件读过具体正文范围，其余条目明确标为只检索符号或仅取得快照，不把这些条目计为全文审阅。

## 证据范围与解释限制

主要正文审查范围为 `hepta-neuron`、`hepta-agentd`、`hepta-intelligence`、`hepta-learning-artifacts`。追踪真实终端结果时另外读取 `hepta-infer-worker-host` 的两个 learning 文件。部分名称查询覆盖整个固定提交的 `codex-rs`，部分只覆盖精确文件或目录；每条查询的 `scope` 和 `command` 是实际边界。

原始结果保留定义、导出、测试、内联 `cfg(test)` 块与文档命中。它们不是经过生产代码过滤的可达调用图。报告的“未发现”指所列查询与读到的函数体内未发现普通产品接线，不是宏展开、所有别名、外部宿主、实际部署或全仓库无调用的证明。报告区分已实现接口、可选进程服务、默认配置、普通 caller 接入和实测行为。

本次为同团队静态审查，不是独立 evaluator 持有评价材料。未修改被审查仓库，未运行 Rust/项目代码、测试、拟合、实验、daemon 或外部服务。源码方法与全部限制在清单中原样保留。

## 路径与字节保真

清单中 `report.path` 和每个查询的 `output_path` 已转换为包内相对路径。`repository` 保留原审查环境的路径，仅表示来源；它不是复现时必须存在的位置。`packaging` 记录收到的报告/清单摘要以及源码未打包的说明。

报告 received/source SHA-256：

```text
f01b3e8d06d04adcf579ca5edf7b365038e42a5df3f22c038e539b3cedf741df
```

收到的原清单 SHA-256：

```text
b34af0556826a3b01230822d122433be3a2d456ffe35485d80f532ff21e4f9eb
```

发布报告 SHA-256：

```text
7b6cd1fed5f05c705e5e419b2c689b93ca1870185b08a8381c74ce32c443391f
```

报告仅将 EOF 的两个 LF 规范化为一个 LF，删除一个多余空行：31,897 字节变为 31,896 字节。正文没有其他改动。清单保留 original received/source 摘要，并将 `report.sha256` 和 `report_published_sha256` 更新为发布摘要。清单同时因相对路径与 packaging 元数据而产生新摘要；16 份查询原始内容的摘要不变。

本说明文件名为 `NATIVE_INTEGRATION_EVIDENCE.md`，校验表名为 `NATIVE_INTEGRATION_SHA256SUMS`；两者不会覆盖研究目录的主 README 或其他包的通用校验表。

## 本地检查与复现

在证据包目录中验证内容文件：

```bash
sha256sum -c NATIVE_INTEGRATION_SHA256SUMS
```

复现需要一个已经包含该固定提交的 Git checkout；不需要构建项目或安装项目依赖。下面命令只执行 Git 只读操作和摘要比对，不启动项目。将第一个参数替换为实际 checkout 的绝对路径，在包目录运行：

```bash
python3 - "/path/to/hepta-private-ci" . <<'PY'
from pathlib import Path
import hashlib
import json
import subprocess
import sys

checkout = Path(sys.argv[1]).resolve()
package = Path(sys.argv[2]).resolve()
manifest = json.loads((package / 'NATIVE_INTEGRATION_SOURCE_SEARCH.json').read_text())
commit = manifest['commit']

def sha256(data):
    return hashlib.sha256(data).hexdigest()

report = manifest['report']
assert sha256((package / report['path']).read_bytes()) == report['sha256']

for query in manifest['searches']:
    stored = (package / query['output_path']).read_bytes()
    assert sha256(stored) == query['output_sha256'], query['name']
    result = subprocess.run(query['command'], cwd=checkout, capture_output=True)
    assert result.returncode == query['exit_code'], (query['name'], result.stderr)
    assert sha256(result.stdout) == query['output_sha256'], query['name']

for path, entry in manifest['files'].items():
    source = subprocess.check_output(['git', 'show', f'{commit}:{path}'], cwd=checkout)
    blob = subprocess.check_output(
        ['git', 'rev-parse', f'{commit}:{path}'], cwd=checkout, text=True
    ).strip()
    assert blob == entry['git_blob'], path
    assert sha256(source) == entry['sha256'], path

print('Verified report, 16 exact query outputs, and 51 fixed source identities.')
PY
```

单独取得某个源码文件时可使用 `git -C CHECKOUT show COMMIT:REPO_PATH`；三个参数分别替换为 checkout 路径、上述固定提交和清单中的精确仓库路径。复现证明输入及检索结果一致，不自动证明人工架构判断或运行时收益。
