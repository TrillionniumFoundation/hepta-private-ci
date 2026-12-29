# 主线 ececf3c5 全量复扫

固定 TrillionniumFoundation/hepta-private-ci 的两个完整提交。GitHub Git trees 分别返回根目录和 23 个一级目录，两个提交共享 18 个一级目录对象，合计读取 28 个不同递归子树。全部响应完整。与 [上一版](../causal_full_main_20261229/README_ZH.md) 比较，增加 454 个路径，替换 6 个，删除 0 个。已逐字节重建两版根树，并核对独立 Git commits 元数据。

| 提交 | Git 根树 |
|---|---|
| a8119162d689c9b5ee950ff85bad29226a501c78 | 5595fc7a1dfc86094605f5a4808268480f705cea |
| ececf3c599e54097f38d7534880b8d00f95c1782 | dfa1f05133c35ad89cf47a2bcdaa0a7a15ff9516 |

460 个新版本路径涉及 379 个不同 Git 对象，按路径共 6,239,410 字节，按对象共 5,919,094 字节。所有不同对象都从固定后版通过 GitHub 的 base64 文件读取接口取得，核对二进制长度和 Git blob 号。原样保留压缩文件、图片和共享库参与哈希，不解压附件，不执行被审查源码或加载库。旧 195 项全部在原增量目录找到。

## 全量统计

| 口径 | a8119162 | ececf3c5 |
|---|---:|---:|
| 路径 | 24,129 | 24,583 |
| 按路径字节数 | 425,216,712 | 431,351,758 |
| 不同 Git blob | 22,753 | 23,114 |
| 按对象字节数 | 415,548,142 | 421,293,382 |
| 不同文本 | 22,078 | 22,424 |
| 文本行 | 5,705,343 | 5,807,232 |
| 路径名含 HCSN | 2,547 | 2,560 |
| 名称或无 NUL 正文中含 HCSN 的路径 | 2,874 | 2,938 |
| HCSN 正则命中的不同文本 | 1,737 | 1,780 |
| HIA 或 .hepta 命中的不同文本 | 1,088 | 1,147 |
| Neuron 或 Cell 相关不同文本 | 557 | 571 |
| 权重编辑相关不同文本 | 261 | 262 |
| 参数场相关不同文本 | 79 | 79 |
| 递归自改进相关不同文本 | 138 | 159 |

口径沿用旧 scan.py。焦点路径计数按路径匹配或正文无 NUL 且含大小写不敏感的 hcsn 字节串。主题只在去重、无 NUL、可解码 UTF-8 的文本上计数，允许主题重叠。增量内 65 个焦点路径，净增加 64 个。主题词与标识符命中数不能换算为能力或完成率。

新 Git 路径清单的 SHA256 为 885dc56cac976dbc250639154d3a67fcf5f92b2cb2a3e02331840122f654d939。每行按 Git blob 号、十进制长度、相对路径用制表符拼接，行尾换行，按整行排序。去重后的逐对象 SHA256 清单摘要为 9110a9c36663c43fd61234c8ade86ff774b6fcfc19163092550ab7d64077c82c。文件模式另由 Git 树核对，覆盖普通文件、可执行文件和一个符号链接的链接目标字节。

## 对干细胞接入的影响

codex-rs 的路径由 10,453 增至 10,469，其中 Rust 源文件由 6,663 增至 6,679。新增 16 项均在 hepta-bellman-operator。原有 5 个 Rust 路径更换对象，另有 1 个文档路径更换。其余增量为 experiments 33 项、research 394 项、tools 11 项。

[Cell 更新入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ececf3c599e54097f38d7534880b8d00f95c1782/codex-rs/hepta-neuron/src/cell_update.rs#L91-L106) 对绑定角色的 InferenceOnly 模式在调用学习器之前返回 InvalidInput。旧宿主实验不能据此推断所有角色都可以发起更新。实际接入仍需核对角色封印及更新模式。[相邻测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ececf3c599e54097f38d7534880b8d00f95c1782/codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs) 覆盖重开、只推理拒绝和三种允许提案的模式。这里只核查代码和引用，没有运行这些测试。

在 codex-rs 的 Rust 文件中，propose_cell_update 从 4 个文件 11 行变为 4 个文件 12 行，新增引用在测试中。with_intelligence_invocation_provider 仍为 1 个文件 1 行，with_published_committed_intelligence_v1 仍为 0，submit_parameter_plasticity_v1 仍为 3 个文件 4 行。行数包含定义、测试及注释，不追踪宏展开、动态调用或生产注册。

## 独立复核

同级只依赖 [causal_full_main_20261229](../causal_full_main_20261229) 的已封存脚本和清单。PRIOR.sha256 固定其原始清单。SNAPSHOT.json 记录两版根目录、一级目录文件数和非默认模式。PATCH.json 各行依次为路径、新 Git blob、字节数、新模式和旧 Git blob，新增项最后一列为空。AUDIT.json 记录两版差异及地址，ECEC.json 记录完整新统计和 Rust 标识符的逐路径行号。

本次用 Python 3.14.4 标准库完成扫描及重放。无原文即可检查清单、根号和已发布指标。

```sh
sha256sum -c SHA256SUMS
python3 -I -B verify_ecec.py
```

完整重放需要 5 个只读输入。最初的 f8348ee4 归档前缀为 184,549,376 字节，恢复目录按 Git blob 号存缺失 400 路径对应的对象。也可用完整同版归档。旧 195 条按相对路径存入 DELTA_TREE。APPEND_OBJECTS 和 EXTRA460 按 Git blob 号存上次 212 路径及本次 460 路径对应对象。EXTRA460 中的 sources.json 汇总路径到对象号及长度，供增量验证使用。目录不分发原始归档、源文件或缓存对象。

```sh
python3 -I -B verify_ecec.py "$EXTRA460"
python3 -I -B ecec.py "$BASE_ARCHIVE" "$DELTA_TREE" "$RECOVERY_OBJECTS" "$APPEND_OBJECTS" "$EXTRA460"
```

默认仅读取并与封存结果逐字节比较。首次写入须显式传入 --record，已有结果拒绝覆盖。
