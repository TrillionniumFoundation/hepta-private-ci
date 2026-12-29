# 全树路径清点与语义审阅覆盖界限

日期：2026-12-29。固定基线：`a8119162d689c9b5ee950ff85bad29226a501c78`。
本页与 [TREE_CENSUS.json](TREE_CENSUS.json) 使用同一个固定 Git 对象。
完成的是全树路径元数据清点和全部模块声明根的关联，不是 24,129 个文件的逐行语义审计。

## 1. 清点结果

| 项目 | 固定基线结果 |
| --- | ---: |
| tracked 叶项 | 24,129 |
| 普通模式 100644 | 24,034 |
| 可执行模式 100755 | 94 |
| 符号链接模式 120000 | 1 |
| Gitlink | 0 |
| 原始 NUL 清点字节 | 3,034,429 |
| MODULES.json 模块 | 40 |
| rootBindings 引用 / 唯一路径 | 46 / 46 |
| sourceEvidenceRoots 引用 / 唯一路径 | 53 / 50 |
| 声明根缺失 | 0 |
| 技术文档路径存在 | 40 / 40 |

全部 tracked 项在此树中都是 blob；其中一个是符号链接，不能把 24,129 解释为普通源码文件数。
递归清点不把目录本身另算一项；未请求 blob 大小，也未为此下载或保存全仓文件内容。

## 2. 一级路径分布

| 一级路径 | tracked 项 |
| --- | ---: |
| `codex-rs` | 10,453 |
| `research` | 9,931 |
| `tools` | 1,488 |
| `qualification` | 683 |
| `experiments` | 575 |
| `docs` | 244 |
| `scripts` | 194 |
| `.github` | 160 |
| `sdk` | 118 |
| `apps` | 93 |
| `(root)` | 33 |
| `qa` | 31 |
| `patches` | 28 |
| `.codex` | 18 |
| `bazel` | 18 |
| `evidence` | 16 |
| `third_party` | 15 |
| `.devcontainer` | 11 |
| `codex-cli` | 7 |
| `.g1` | 6 |
| `.vscode` | 3 |
| `external` | 2 |
| `.cargo` | 1 |
| `scratch` | 1 |

扩展名按小写的最后一个后缀分类；无后缀记 `(none)`，例如 `.tar.gz` 计为 `.gz`。
完整扩展名分布在 JSON 中；数量最多的十五类如下。

| 最后后缀 | tracked 项 |
| --- | ---: |
| `.rs` | 7,005 |
| `.json` | 6,744 |
| `.py` | 3,036 |
| `.md` | 2,164 |
| `.snap` | 751 |
| `.ts` | 717 |
| `.txt` | 591 |
| `.toml` | 280 |
| `.log` | 274 |
| `(none)` | 252 |
| `.sql` | 241 |
| `.bazel` | 233 |
| `.gz` | 213 |
| `.golden` | 157 |
| `.npz` | 145 |

## 3. 全部 40 个模块声明根的关联

匹配规则是路径恰好等于声明根，或以“声明根加 `/`”开头；没有通配符推断。
每个根的命中数量、扩展名、首尾样例及全部成员路径的摘要保存在 JSON 的 root_census。
各模块保留原始 rootBindings、sourceEvidenceRoots、状态字段以及去重后的匹配数量。

全部 40 个模块声明 sourceStatus=existing_bound；lifecycle 为 existing 的有 15 个、target 的有 25 个。
production_implementation=true 的声明只有 objective.compiler 和 cognitive.store，其余 38 个为 false。
这些是固定注册表的原始声明；目录存在或该布尔值均不构成编译、接线或生产执行证据。

rootBindings 去重覆盖 1,758 项，sourceEvidenceRoots 去重覆盖 1,923 项；两者并集也是 1,923 项。
另外 22,206 项未命中这份模块注册表的声明根，但已经包含在全树清点内。
这些路径包括研究、测试、工具和上游框架内容；本统计不推断其功能归属或完成程度。
没有发现一个 tracked 路径被多个模块的 rootBindings 同时绑定；证据根的重复引用另行去重。

| 模块 | lifecycle 声明 | binding 根数 | evidence 引用数 | 去重并集项数 | 缺失根 |
| --- | --- | ---: | ---: | ---: | ---: |
| `platform.types` | existing | 1 | 1 | 54 | 0 |
| `platform.wire` | existing | 1 | 1 | 18 | 0 |
| `kernel.authority` | existing | 1 | 2 | 70 | 0 |
| `kernel.operations` | existing | 1 | 4 | 382 | 0 |
| `kernel.evidence` | existing | 1 | 1 | 54 | 0 |
| `runtime.supervisor` | existing | 1 | 1 | 84 | 0 |
| `runtime.fleet` | existing | 1 | 1 | 23 | 0 |
| `runtime.agentd` | existing | 1 | 1 | 175 | 0 |
| `runtime.codex` | existing | 2 | 2 | 17 | 0 |
| `auth.authbus` | existing | 2 | 2 | 33 | 0 |
| `secrets.heptabao` | existing | 2 | 2 | 21 | 0 |
| `inference.control` | existing | 2 | 2 | 32 | 0 |
| `inference.worker` | target | 1 | 1 | 70 | 0 |
| `objective.compiler` | target | 1 | 1 | 25 | 0 |
| `utility.ndu` | target | 1 | 1 | 60 | 0 |
| `neuron.runtime` | target | 1 | 1 | 156 | 0 |
| `intuition.policy` | target | 1 | 1 | 17 | 0 |
| `prompt.registry` | target | 1 | 1 | 14 | 0 |
| `prompt.optimizer` | target | 1 | 1 | 26 | 0 |
| `context.compiler` | target | 1 | 1 | 17 | 0 |
| `intelligence.control` | target | 1 | 1 | 50 | 0 |
| `cognitive.types` | target | 1 | 1 | 22 | 0 |
| `cognitive.store` | target | 1 | 2 | 119 | 0 |
| `cognitive.read` | target | 1 | 1 | 11 | 0 |
| `memory.retrieval` | target | 1 | 1 | 19 | 0 |
| `memory.federation` | target | 1 | 1 | 7 | 0 |
| `knowledge.graph` | target | 1 | 1 | 9 | 0 |
| `compact.engine` | target | 1 | 1 | 28 | 0 |
| `learning.ledger` | target | 1 | 1 | 56 | 0 |
| `learning.operator` | target | 1 | 1 | 29 | 0 |
| `learning.eval` | target | 1 | 1 | 73 | 0 |
| `learning.artifacts` | target | 1 | 1 | 72 | 0 |
| `learning.plasticity` | target | 1 | 1 | 26 | 0 |
| `automation.taskflow` | existing | 1 | 1 | 73 | 0 |
| `channel.matrix` | existing | 2 | 4 | 105 | 0 |
| `browser.servo` | existing | 2 | 2 | 34 | 0 |
| `ui.control` | target | 1 | 1 | 51 | 0 |
| `ui.native` | target | 1 | 1 | 6 | 0 |
| `control.runtime` | target | 1 | 1 | 66 | 0 |
| `control.engineering` | target | 1 | 1 | 77 | 0 |

## 4. 语义精读范围与清点范围分别记账

当前专题审阅集中在 Cell、持久 owner、学习/更新准入、Agentd 消费者和 HIA 数值执行边界。
具体源码结论、修复、测试以及未闭合接口分别见以下记录；本清点不增加它们的执行通过数。

| 专题 | 精读内容及证据文件 |
| --- | --- |
| Cell 与调用接线 | [IMPLEMENTATION_AUDIT.md](IMPLEMENTATION_AUDIT.md)：契约、角色、内核、mixed、执行、更新、owner、history、split 及 Agentd 消费边界 |
| 精确状态迁移 | [TYPED_SPLIT_PLAN.md](TYPED_SPLIT_PLAN.md)：Q61 分裂、typed genesis、journal 与 replay；设计项未计为实现 |
| HIA 执行 | [HIA_EXECUTION_AUDIT.md](HIA_EXECUTION_AUDIT.md)：field/phase wrapper、TemporalTrace V2 与运行身份 |
| 本轮条件理论与原语 | [REVIEW_GAIN.md](REVIEW_GAIN.md)、[ASYNC_THEORY.md](ASYNC_THEORY.md)：精确有理数、异步合同、整数舍入、独立核对 |

这些专题记录本身分别固定源码身份；它们不表示整个 hepta-neuron 或所有关联 crate 的每一行都经过同等深度审阅。
本页没有对其他 40 模块开展全量语义审阅，没有运行整个 workspace 的构建，也没有用路径数量推算 RSI 完成率。

## 5. 已交付参考提交的增量

父任务标记已发布的参考提交为 `4d328bcbf01400e869a8cb0206411a577e471ec0`；本清点核对其本地 Git 对象。
它相对于直接父提交 `07f94a79bc2ee49a004fd1d5b11a257c659bf0e1` 改变 **27 个路径：23 新增、4 修改**。
其中 codex-rs 为 3 项、docs 为 1 项、research 为 23 项。
它相对于本页 a8119162 基线改变 **180 个路径：174 新增、6 修改**。
后一范围包含该区间的并发累计变更，不能全部归给本轮单个补丁。
两种比较的原始 name-status 输出摘要、计数和命令分别保存在 JSON 的 delivered_reference。

## 6. 身份与复现命令

树对象：`5595fc7a1dfc86094605f5a4808268480f705cea`。
原始 NUL ls-tree 输出 SHA-256：`a2e6f85e921b3df785e74d421b7b4bb5f76313f95fb7f18f82c916126220a7e0`。
MODULES.json 原始字节 SHA-256：`be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`。
JSON 不保存 3 MB 全清单；根成员摘要由 UTF-8 路径按字节排序、逐项添加 NUL 后计算。

在仓库根目录运行以下命令。清点命令必须保留 `-z`，且不要添加 `-l`。

```bash
git ls-tree -r -z --full-tree a8119162d689c9b5ee950ff85bad29226a501c78 | sha256sum
git show a8119162d689c9b5ee950ff85bad29226a501c78:docs/modules/MODULES.json | sha256sum
git diff-tree --no-commit-id --name-status -r -z --no-renames 07f94a79bc2ee49a004fd1d5b11a257c659bf0e1 4d328bcbf01400e869a8cb0206411a577e471ec0 | sha256sum
git diff-tree --no-commit-id --name-status -r -z --no-renames a8119162d689c9b5ee950ff85bad29226a501c78 4d328bcbf01400e869a8cb0206411a577e471ec0 | sha256sum
```

以下只读脚本复算全树分布及全部模块根命中计数，不读取每个 blob 内容：

```python
from collections import Counter
from pathlib import PurePosixPath
import json, subprocess

base = "a8119162d689c9b5ee950ff85bad29226a501c78"
def git(*args):
    return subprocess.check_output(["git", *args])
raw = git("ls-tree", "-r", "-z", "--full-tree", base)
paths = [row.split(b"\t", 1)[1].decode("utf-8")
         for row in raw.split(b"\0") if row]
mods = json.loads(git("show", base + ":docs/modules/MODULES.json"))["modules"]
print("tracked", len(paths))
print("top_level", Counter(p.split("/")[0] if "/" in p else "(root)" for p in paths))
print("extensions", Counter(PurePosixPath(p).suffix.lower() or "(none)" for p in paths))
for module in mods:
    roots = [r["path"] for r in module["rootBindings"]] + module["sourceEvidenceRoots"]
    matches = {root: [p for p in paths if p == root or p.startswith(root + "/")]
               for root in roots}
    print(module["id"], {root: len(members) for root, members in matches.items()})
```

统计对象是固定提交；当前工作区的新文件不会反向进入该基线的计数。
