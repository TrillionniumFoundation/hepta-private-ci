# D：ActionOnly dual head 的原包资格与上游源映射

这份材料把 D 的 **23 个最终 Rust 源文件**准确映射到原提交 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`。它们是 13 个已有文件的修改、10 个新增文件；完整 selected 范围由 222 项变成 232 项，另 209 项逐字段不变。可以据此构造以该提交为唯一父的正常候选分支。

实际执行的完整 Neuron 测试记录为 **397 PASS、0 FAIL、0 SKIP**，含 14 个指定名称及两个真实进程退出父测试。测试后原 `just fix` 和 `just fmt` 成功；最终字节没有再执行测试，不能把这段序列写成“最终同字节重测 397 通过”。

## 1. 原父与实际文件

原父 Git commit 的 raw body 已读取并重算 SHA-1，结果仍为上述 `113391…`；它指向根树 `1d135473c81fadf42ea8617b2fc6ce8c7de28783`，真实 `codex-rs` 树为 `0b9b8a739d4de1a3ab6a5e34fcf521ac2391dde1`。本次没有写 Git 对象、index、commit 或远端引用。

原 222 件完整正文共 2,074,209 B，逐一核对 size、SHA-256、Git blob 和 mode，再重建全部 19 个 selected 子树。三包根树精确匹配真实父 `codex-rs` 树中的条目：

| 完整包 | 原文件数 | 最终文件数 | 原包根树 | 最终包根树 |
|---|---:|---:|---|---|
| `hepta-neuron` | 165 | 175 | `5086f880351f43359b0e18888112e884d6a67ba4` | `4e0c509ebf90a42f9217038f1c4dbdb3d83da58f` |
| `hepta-infer-core` | 20 | 20 | `fb6b70f63ab90f56349a74532fa61480ecc35932` | 相同 |
| `hepta-types` | 37 | 37 | `ee71d3c1aa9bceae6bab9f304fc75e115dc49297` | 相同 |

23 个最终候选正文共 260,679 B。13 个 before 原件逐字等原父正文；10 个 new 路径在完整原 Neuron 树中不存在。最终 selected232 的规范 JSON 摘要为 `ea65ca45b718cb825751334bf47cb516a739330571efd1930509733fbb354970`。完整逐文件关系见 [PARENT_MAPPING.json](PARENT_MAPPING.json) 与 [FINAL_SELECTED_232.json](FINAL_SELECTED_232.json)。由最终 232 表和 23 项的 before/new 分类，可以重构原 222 表。

本地对象库缺少两个 nested tree 对象。第一次严格 raw-object 读取因此失败，记录保留；其内容随后由完整原正文重建，再沿已实际读取的原父树锚定。它们没有被冒称为本地对象读取成功，也没有被当成源码不匹配。独立根审另外重建了同一映射，见 [ROOT_INDEPENDENT_PARENT_MAPPING.json](ROOT_INDEPENDENT_PARENT_MAPPING.json)。

只含上述 23 源变更、尚未增加本证据目录的候选根树为 `479d5f3401ee678818de3023fa273543e706f04e`。这是纯字节计算的树身份，不是已创建的 commit；加入证据文件后的根树另由发表者构造与核对。

## 2. 私有执行快照与上游提交的区别

D 原生门在独立私有 A-derived 源快照中执行。基线共有 10,310 项，其中上述三个完整包从原 113391 的 222 项重建，另 **10,088 项来自 A final 的已冻结实际输入**。叠加 D 的 23 项后为 10,320 项；测试产生唯一配置内的 JUnit 文件后，物理记录为 10,321 项。

因此，整个 10,320 项不能称为原 113391 全工作区。私有 Git baseline `ad5e8906e85f315a68f3d8e687bdb2b22575fbd7` 也不是本次发表的上游父提交。全局 lock 保留同一组 1,529 个 package 身份、版本、source 与 checksum，但有四条未选包依赖边的派生差异；本次发表计划不携带该派生 lock。实际 fresh `cargo tree` 回执的本地闭包仅为上述三包。这里保留了真实执行环境与闭包证据，不把它扩大为整个上游 commit 或全工作区门禁。

本次使用原 10,310 项 metadata 加 23 个实际候选，独立重算了下列摘要；并未重新读取 10,088 项当前正文：

| 阶段 | 10,320 源项摘要 |
|---|---|
| 实际测试 | `d26ced615e16b1934e2d6533e577f87b988a35e08a5aee0205a56effff358958` |
| 原 fix 后 | `42e9e0fae85590b06e5d4650fdffc678aff785814307bd1308957c8bc31fea32` |
| 原 final format 后 | `e0bb7b9ebe299edc4311d0adcd5cb066cd2ccd2ca57df1b8ca6a56d17f033133` |

最终加精确 JUnit 项的 10,321 物理摘要是 `159b87255e4bd4cb3ee38f68ae5a26bcb1e9f19d13e97a41d96baceaebe01ee8`。JUnit 没有被通配排除，也不作为仓库源文件发表。

## 3. 五个实际阶段与测试后差异

| 原阶段 | recipe exit | 回执中的命令墙钟秒数 |
|---|---:|---:|
| fresh 三包 graph | 0 | 7.6744 |
| initial `just fmt` | 0 | 1.7608 |
| 完整 `just test -p codex-hepta-neuron --offline --locked --test-threads 2 --status-level skip` | 0 | 104.2924 |
| `just fix -p codex-hepta-neuron --offline --locked` | 0 | 55.5940 |
| final `just fmt` | 0 | 0.8470 |

五份完整原回执的前后 source/physical 摘要、前序 receipt SHA、退出与源码门、无残留进程记录相互一致。回执内 397 条 PASS 记录的 index 与 `(binary,name)` 均唯一，14 个指定名称各出现一次。原回执同时记录 JUnit 与 raw log 的对应关系；本次小包独审没有重新取得 stderr/JUnit 正文，因此将“回执一致性核验”与“原始日志逐字再审”明确区分。见 [RECEIPT_CHAIN_REVIEW.json](RECEIPT_CHAIN_REVIEW.json)。

测试后唯一变化是 `cell_head_dual_types.rs`：在原 `u128` 域和原 `mantissa != 0` guard 下，`mantissa % 2 == 0` 改成 `mantissa.is_multiple_of(2)`，随后 rustfmt 移动一个左大括号。除数是非零常数 2，两表达式对所有 `u128` 等价；原零编码、分支、数据布局和错误种类不变。完整测试前正文、最终正文与 [TESTED_TO_FINAL.patch](TESTED_TO_FINAL.patch) 已逐字重构核对。其余 22 项 tested/final 身份相同。

原 fix 曾尝试两个私有模块方法引用，产生 E0603，随后 Clippy 撤回建议。对应 test 源仍为原 tested 字节，不能隐藏这些诊断或把“recipe exit 0”写成“没有任何编译诊断”。两份已有根审保留了具体 stderr/readback 范围。

## 4. 失败与成本的保留

前一真实 D 测试周期为 397 项中 393 PASS、4 FAIL、0 SKIP，recipe 100、controller 1。四项 fixture 在实际 binding 最小 width 5 之前传入 1/2 维，后续仅将真实输入、head 和 features 零扩到 5，原生产约束不变。旧源、JUnit、回执 SHA `41051971c0e856d911c5ed22549573c9b172f5bc7790345869400f9d940db3c7` 和失败结论保留，没有继承 A 或 Worker 的 PASS 来补齐。

本轮五条 recipe 墙钟之和为 170.168529 秒，记录的 cgroup 命令 CPU 之和为 93.543318 秒。这些值不覆盖全部源准备、快照校验、上传下载、格式准备、归档、评审、排队或未知耗时。旧周期和准备费用分项保留在原 summary，未知项不是零；不能将这两项加总称为端到端训练成本或速度优势。

## 5. 可复核材料与发表范围

原发表小包为 72,696 B、48 个唯一 regular 成员，SHA-256 `e4e14d4d4ef903bd444fb851284eb80a46acb0b961096458d4a9c6a51834cd4e`。本次按固定文件版本分两块读回，全部 47 个 manifest indexed 成员加 manifest 本身已独立核验。

原完整资格包仍在原保全位置：`qualified-package.tar.xz`，4,490,116 B、687 个成员，SHA-256 `7b9cd4261d5be72012dd9805fe3b1b8682a7228a6ee8210bcc3b091fe4bc5a6d`。此处记录其归档者的保全回执与精确身份；本次未再次传输或独立逐成员审完该大包。

本次发表计划为：23 个实际最终源，加本目录中数量受限的资格摘要、五份原回执、源映射、selected 表、失败与差异记录、独立审核。原 13 个 before 不在仓库重复复制，因为已被原父 Git 对象绑定；临时 private checkout、target/JUnit、派生 Cargo.lock、其余 A-derived 代码均不在提交计划内。没有新项目执行，没有 HIA/模型执行，没有共识、奖励或自动部署动作。
