# 当前 main 全字节清点与分支关键路径增量

本清点使用根任务固定的 `remote-heads.tsv`，副本为 [current.tsv](current.tsv)。基线是 `research/cell-r11/scope/second`，当前主线固定为 [`e76b324a27d8fdb4a3aeddbf2794123c860c48d5`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e76b324a27d8fdb4a3aeddbf2794123c860c48d5)。快照之后的远端变动不包含在本分母内。

后续补审已覆盖这份快照中原先只登记名称/SHA的301个HIA名称头，见[补审报告](../hia_branch_followup/README.zh-CN.md)。两组现共绑定5796×21=121716个关键路径位置；下文保留最初清点阶段的分母与来源，不改写历史清单。最新main b49的两文件增量另见[主线复核](../main_followup.md)。

## 当前 main 的字节覆盖

|指标|结果|
|---|---:|
|固定 main 跟踪文件记录|12,548|
|逐文件读取并 SHA-256 的工作树语义字节|175,723,743|
|Rust 文件|6,834|
|Python 文件|532|
|Markdown 文件|621|
|`.hia` / `.hepta` 文件|0|
|Hepta Cargo 包元数据|52|

[main-summary.json](main-summary.json) 给出扩展名计数和边界；[main-files.jsonl.gz](main-files.jsonl.gz) 逐路径记录字节数与 SHA-256，仅含清单，不携带文件内容；[hepta-cargo.json](hepta-cargo.json) 保存 52 个包的名称、路径和直接/开发依赖元数据。包数量和依赖表不代表编译或部署成功。

原主线工作树清点跟随仓库内的一个符号链接：`codex-rs/vendor/bubblewrap/LICENSE` 指向同目录 `COPYING`，因此这个文件记录计入目标的 25,383 字节，链接 blob 自身则为 7 字节。上表按原清点工作树语义统计，不混称为唯一 Git blob 总字节。复验器只解析固定树内部的跟踪目标，拒绝外部目标和循环链接。

[verify_main.py](verify_main.py) 从固定 commit 的 Git blob 重新计算全部清单内容及包元数据，不依赖当前工作树是否有其他修改，也不更改 checkout。结果保存于 [main-verification.json](main-verification.json)。

```bash
python research/cell-r12/inventory/verify_main.py --repo .
```

**全部跟踪文件的字节均覆盖，不等于全部文件已经逐行语义审阅。** 这次字节清点不遍历全部历史、不访问 LFS 后端，也不表示每个包已执行测试。

## 分支关键路径覆盖

|指标|结果|
|---|---:|
|基线分支头|6,743|
|当前分支头|5,796|
|新增 / 同名移动 / 消失|30 / 45 / 977|
|名称与 SHA 均不变|5,721|
|名字含 HIA、只记录引用|301|
|有 commit、根树和关键路径绑定的非 HIA 头|5,495|
|非 HIA 不同 commit / 根树|5,342 / 5,308|
|同 SHA 复用 R11 绑定|5,420|
|本轮新读取 commit / 根树|75 / 74|
|新读取根树递归文件位置累计|976,779|
|新读取根树不同路径|26,837|
|关键路径数|21|
|关键路径存在/不存在绑定格|115,395|
|新增/移动头中相对同名旧头不同的绑定格|438|

原 R11 两份 `bindings.csv.gz` 的表头均为 21 条关键路径，不是 29 条。本次严格沿用这 21 条以保持可比性。HIA 名称判断沿用 R11 的大小写不敏感子串规则，而非根据源码内容重新分类。

75 个新增/移动头均为非 HIA。当前 HIA 头没有新增/移动；有 1 个旧 HIA 引用未出现在当前快照。该消失只是观察结果，本任务没有删除或移动任何远端分支，也不推断其原因。

## 主要结果

|关键路径|R11 第二次快照存在的头|当前存在的头|当前 main|
|---|---:|---:|---|
|`codex-rs/hepta-neuron/src/cell_roles.rs`|30|30|缺少|
|`codex-rs/hepta-agentd/src/terminal_host.rs`|2|2|缺少|
|`codex-rs/hepta-agentd/src/shared_terminal_replay.rs`|2|2|缺少|
|`codex-rs/hepta-intelligence/src/cell_circuit_route.rs`|174|194|存在|
|`codex-rs/hepta-neuron/src/weight_edit.rs`|165|191|存在|
|`codex-rs/hepta-neuron/src/head_learning_contract.rs`|164|190|存在|
|`codex-rs/hepta-neuron/src/hcsn_qvi.rs`|169|195|存在|

七类定义路径与 Rust 路由路径同头存在仍为 2；七类定义路径与显式 V4 宿主路径同头存在为 0。`terminal_host.rs` 位于 R10 研究头 `15bcef428334d8af90779463bf1aab84e7480193` 及 R11 研究头 `3442fe7b416365b0ed565705ebe89cb3679832d3`。这里统计的是精确路径共存，不能据此宣称已编译、已路由、已运行或完成集成。main 的两项关键路径缺失已另外直接以固定 commit 的 `git ls-tree` 核对。

完整 21 路径计数在 [key_path_counts.csv](key_path_counts.csv)，精确 branch/commit/tree/blob 绑定在 [heads.csv.gz](heads.csv.gz) 与 [bindings.csv.gz](bindings.csv.gz)，重点路径对应分支在 [key_presence_refs.csv.gz](key_presence_refs.csv.gz)。

## 方法与证据链

1. 核验 R11 基线分支清单与 heads 的 SHA-256、分支名和提交绑定、关键路径列以及共同出现矩阵。
2. 以当前分支名称和 commit SHA 与基线比较；仅相同 SHA 的 5,420 个非 HIA 头复用旧绑定。
3. 在独立 bare 仓库中，以 `--depth=1 --filter=blob:none --no-tags` 精确读取 75 个 commit，不检出、不更新任何远端 ref。
4. 对每个新 commit 的对象内容重新计算 Git SHA-1，核验其根树；每个不同根树执行 `git ls-tree -r -z --full-tree`，提取 21 路径 blob 绑定。
5. 写出 [provenance.csv.gz](provenance.csv.gz) 标明每行是 fresh 还是 inherited，另记录引用差异、绑定差异、根树遍历摘要和输出摘要。

`fresh_commits.csv` 记录新 commit 的根树与对象内容 SHA-256；`fresh_tree_scans.csv` 记录每棵新根树的路径数、类型/模式统计与完整 NUL 分隔 ls-tree 输出的 SHA-256。`digests.json` 记录输出文件摘要，`summary.json` 同时保存所依赖基线文件的摘要。

复建代码为 [rebuild.py](rebuild.py)，需要基线目录、当前目录的 `current.tsv`，以及已经包含精确 commit/tree 的独立 bare 仓库。示例：

```bash
python rebuild.py --baseline /path/to/research/cell-r11/scope/second --git-dir /path/to/inventory-git
```

本轮已独立检查输出摘要、当前所有非 HIA 分支的 SHA 覆盖和 main 精确路径缺失。

## 资产边界

此目录只包含清点表、摘要、可复验脚本和验证结果，没有 Git 对象数据库、运行环境、凭据、网络请求日志或原始源码副本。`main-files.jsonl.gz` 使用固定 gzip 时间戳压缩。`digests.json` 是分支复建脚本输出摘要；`artifact-digests.json` 覆盖最终目录资产及同级的文献笔记。

## 明确限制

- 这是固定分支头的 commit/tree/关键路径增量清点；本轮没有逐行精读或测试全部分支。
- 同 SHA 复用行继承 R11 清点证据，本轮没有重新下载/读取这些旧 Git 对象。
- 本轮没有重新统计全部分支源码字节、总行数或完整文件内容，因此不沿用 R11 的总行数作为本次实读量。
- HIA 分支仅记录引用，没有展开或修改。
- 路径存在和同头共存不证明调用可达、训练有效、部署完成或 RSI。
- 引用消失的原因不在本清点证据范围内。
