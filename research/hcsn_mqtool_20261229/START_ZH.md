# HCSN 0.1B 离线多跳编辑工具

这个包用于确定性的实体关系查询。你提供事实和有序关系，程序将键和值直接写入 24 层模型，再从实际前向状态解出经过的实体。无需网络、训练、GPU 或原始题库。需要 Python 3.10 以上和 NumPy，实测 Python 3.12.16、NumPy 2.3.5。解压后在本目录运行。下文命令使用本地 SQLite 文件，请为每个实验选择独立的新文件名。

## 三分钟试用

```sh
python -B mq.py --state demo.db init --facts demo.json
python -B mq.py --state demo.db query Q1 P50 P26 P27 P30
python -B mq.py --state demo.db replace Q2 P26 Q8 --expect 0
python -B mq.py --state demo.db query Q1 P50 P26 P27 P30
python -B mq.py --state demo.db undo --expect 1
python -B mq.py --state demo.db status
```

首个回答为 Q5，第二步关系更新后回答为 Q10，撤回后恢复到 Q5。版本从 0 升至 1 再升至 2。每次修改都检查 `--expect` 所给版本，过期请求被拒绝。新建空图只需 `init`。每次启动都会重建并校验 208 个张量，多次查询可复用 Python 会话。

## 自定义输入

参照 demo.json 编写一个 UTF-8 JSON 数组。每项依次为主体 ID、关系 ID、目标 ID，全部使用字符串。主体和目标可用 Q1 至 Q4294967295，关系可用 P1 至 P65535，数字不能带前导零。一个主体加一个关系只能指向一个目标。最多 6,144 个有效键。发生歧义时需要先自行确定数据含义。事实可以自定义，不会联网校验 ID 或名称。

```sh
python -B mq.py --state demo.db query Q1 P50 P26
python -B mq.py --state demo.db query Q1 P50 P26 P27
python -B mq.py --state demo.db delete Q3 P27 --expect 2
python -B mq.py --state demo.db query Q1 P50 P26 P27 P30
python -B mq.py --state demo.db add Q3 P27 Q4 --expect 3
python -B mq.py --state demo.db apply batch.json --expect 4
python -B mq.py --state demo.db undo --expect 5
```

上述命令承接前一节的版本 2。删除后四步查询会返回 `unresolved`，仅保留 Q2、Q3 的已确认前缀，`answer` 为空。缺边、未成功解码都不会使用前缀作为最终答案。结构化查询支持 1 至 4 步，超过上限不截断。`add` 仅用于不存在的键，`replace` 仅用于已有键且目标必须变化，`delete` 仅用于已有键。批量 `apply` 在同一事务内先释放后分配槽位，不允许同一键出现两次。一次 `undo` 撤回一个完整事务，版本继续递增。

### 可选英文问法

```sh
python -B mq.py --state demo.db ask "Which continent contains the country of citizenship of the spouse of the author of River Elm?" --labels labels.json
```

labels.json 提供彼此独立的实体表和关系表，每项为名称、ID。英文规则只覆盖既定词组与关系 ID。实体名用于定位起点，关系表用于限制合法关系，新增关系名称不会自动学会语义。自定义关系请优先使用结构化查询。英文解析可能误解省略、所属和修饰顺序。未能解析或超过四步会拒绝，返回 `declined`。有效输出仍须检查 `start` 和 `relations` 是否符合意图。

### 批量使用 Python

```python
from tools.hcsn.mqtool_20261229.session import Session

with Session("demo.db") as s:
    print(s.status())
    print(s.query("Q1", ["P50", "P26"]))
    rev = s.status()["revision"]
    print(s.apply([["add", "Q90", "P100", "Q91"]], rev))
    print(s.undo(rev + 1))
```

## 可选 MQuAKE 导入

仅在自备上游 princeton-nlp/MQuAKE 提交 `fb43dadc2d8cd19d08ce81c63d957b59deb3f3cd` 的原版文件时使用。指定目录中的 MQuAKE-CF-3k-v2.json 和 MQuAKE-T.json 需保持原始文件名和内容。两个图独立初始化。图导入只需要相应文件，英文 `ask --source` 则需要两份文件建立共享词表。压缩包不含这两份文件、它们的事实、标签、词表或逐条预测。

```sh
python -B mq.py --state cf.db init --source "$SOURCE" --world CF-3k-v2 --edited
python -B mq.py --state cf.db undo --expect 1
python -B mq.py --state t.db init --source "$SOURCE" --world T
python -B verify_import.py "$SOURCE" T
python -B verify_import.py "$SOURCE" CF-3k-v2
```

导入器仅解码 `orig.triples` 和 `orig.edit_triples`。默认保存原图，指定 `--edited` 则新增可撤回的编辑版本。编辑后全模型摘要需与既有专化实验一致。原图对尚未新增的键完全停用驱动行，CF 原图摘要因此不同于预占空值行的实验。核验脚本分别对编辑后、回退后全部有效键做真实前向，输出汇总。

## 校验、成本和边界

```sh
sha256sum -c SHA256SUMS
python -B check.py
```

第一行适用于提供 sha256sum 的环境。自检使用临时目录，复验四步传递、替换、删除、插入、撤回、重新打开、写入中断、损坏检测、切断物理权重和 6,144 键满载。可与 REFERENCE.json 比对。每次前向实际使用全部 100,824,092 个 F32 参数，权重约 385 MiB，另有中间张量及导入开销。启动会分配内存展开全部层，满载自检需要较多 CPU 时间。

每次值替换写 4 组各 32 个输出系数，增删键还写 4 组各 48 个驱动系数和 1 个偏置。object.hepta 随包保留作为参考，运行使用 NumPy 生成相同的 32 位字并逐次对照物理写入器。每次成功提交都保存当前有效槽位的键及第一阶段真实输出列，经四阶段一致性检查后落盘。每键原始快照 136 字节，另有数据库页和历史版本开销。重启依照快照重建并验证模型 SHA-256。答案只从物理前向取得。

会话文件含可还原的事实和撤回历史，属于明文本地数据。删除仅改变当前图，历史仍可用于撤回。操作系统若保留副本或旧数据库页，也可能残留旧值。摘要用于识别意外损坏，不提供来源认证。该工具面向离线实验，未提供多用户访问控制、加密、自动事实审校或通用语言理解。
