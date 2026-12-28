# Stats-only 原生实际回执：独立审阅附记

日期：2026-12-14。对应固定提交 `25cd3427e015c2a751617d6f6501c55cc375f951`。本文补充此前 `INDEPENDENT_REVIEW.zh-CN.md` 的执行前审阅，原文件和首次 prepare 记录保留不覆盖。

## 已观察到的结果

新 `head_sdd_compile` 由实际 ROG 构建并执行。固定 baseline 请求通过两个 shard 的 SDD 准入、规范统计合并和共用 ridge compiler；返回的**完整 candidate 对象**与前次实际 row-witness native 输出一致，head digest 均为：

`8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`。

新数值声明的统计摘要为：

`3fc073d98e3e2553dd3dfbfb882679b097991407987eafb63ecc0cd1ae7308cc`。

它与旧行见证统计摘要不同，符合约定的独立域。新路径没有接收 rows 或 generator seeds，没有运行 consumer，也没有安装 head 或执行动作。既有 consumer 的 6 次成功、1 次范围拒绝只是由候选完全相等而得到的历史引用。

| 固定运行项 | 实际结果 |
|---|---|
| 完整 `codex-hepta-neuron` crate | 334 tests run，334 passed，0 skipped |
| 新增 SDD 单测 | 7 个在原始 nextest 日志中实际运行并通过 |
| baseline | exit 0 |
| 仅 `G[0,1]+1` | exit 1，`Error: AsymmetricGram` |
| 仅 `G[0,0]=0` | exit 1，`Error: NotDiagonallyDominant` |
| 冻结 checker | 27 项为 true；未改阈值或 fixture |

## 独立读取和计算

`read_native_actual.py` 没有调用 binary 或重新执行资格脚本。它核对 ZIP 总字节/摘要、51 个成员的字节数和 SHA、提取内容，以及回执 `SOURCE_MANIFEST` 的全部条目与 Git 固定提交中的原字节。三个 fixture 的实际 input SHA 和原始 stdout/stderr 与冻结请求对应。前一次 `FROZEN_INPUT_REVIEW.json` 连接实际五源、每片规范运输和当前 wire；这次再连接到真实返回值。

审阅脚本直接使用实际输出 G/RHS 和参数，独立重算全部动作的整数正规方程残差、向上界、精确 Fraction 参数误差平方和，以及参数改动平方和。结果如下：

| 动作 | 最大绝对 Q72 残差 | 向上参数误差界（Q24 word） |
|---|---:|---:|
| call | `47516494505967616` | `32` |
| put | `46777622692102144` | `32` |
| continue | `52565451900715008` | `36` |

三个真实 Fraction 参数误差平方均小于 1 word²，并分别不大于对应返回界的平方。精确全值保存在 JSON 中；这里没有用 float 近似代替原比较。总参数改动平方为 `312585986475541` Q48，满足预先冻结的 `4Q²` 预算；误差界满足预先冻结的 256 word 门。未修改 prior、λ、动作顺序或 bias 处理。

## 源与包身份

- 实际 ZIP：80849 bytes，SHA `bf5f48249a4d51d9ab9ce141c0c338b7cbb54dcda8e7f28e50946db357754063`。
- 实际 baseline stdout：4379 bytes，SHA `d813e8164351d9e4314765f17fc35e1e65d37dab7beeb6f4acb1630fb43fc95e`。
- 实际 checker 结果 SHA：`134698de2c9c116007583d4d82446e15d892c209cc459e10f4792cc8bebc9faa`。
- 实际 binary 报告：16461792 bytes，SHA `3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399`。本地包未包含 binary 本体；此值来自真实运行和兼容性报告的一致记录，本审阅未重新读取远端 binary 字节。
- 执行时 example SHA：`7c0af1981c424fafee990400b2fcdb9192e68b2cc8315bbf8526a30d402121c8`；执行时 core SHA：`0824475ebe0e532c40fecbfdf76d8fbe9cafa0486e3d1674424b60793e2a92df`。
- Python 执行源 SHA：`1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2`，与 prepare 和首次冻结快照一致。

回收目录为 `runtime-audit/native-sdd-conformance-20261214/attempt1/`；各源的完整前后摘要在原 `SOURCE_STAGE_ATTESTATION.json` 和本审阅 JSON 中。

## 格式补丁审阅

回收 patch 为 31400 bytes，SHA `00c4b7451778c8c66c0adf99052f6bc942691b8c73bbad36d52ddc38a820a51c`。人工逐段审阅确认只涉及 4 个源码文件的排版、尾逗号、import 拆行/顺序，以及测试中一个单表达式 closure 的等价 block；没有计算、准入门、常量、摘要内容、fixture 或错误类型改动。`lib.rs` 前后字节一致。

另在独立临时目录将 patch 应用到返回的执行前快照，所得 5 个文件均逐字节等于返回的 post-format 快照。受限 token/import 比较提供补充核对；它明确只处理上述已人工检查的格式情况，不是一般 Rust 语义等价证明。

原始记录显示**未在 fix/fmt 后重复测试**。排版后的 example SHA 为 `19bf05466b0e23bf237932d1d381ed14be0144a9ae39ac17e7cceb11d99cff50`，core SHA 为 `5ba02fffc36522cfd9d5e249742fa8e02fde4298da065b0c03a38764a3fd5d49`。本次执行证据仍绑定前述执行前字节，不混淆源码阶段。

## 时间含义与结论范围

ROG 包记录 build 4.916947 s；完整 test stage 12.119871 s，其中 nextest summary 6.984 s；包含 Python 启动/退出的 conformance stage 0.064138 s。checker 内部记录 0.023250 s，包含三个 subprocess 调用、文件读取、精确输出核验和 binary hashing，且不含末尾结果写入和打印。因此这个值不能当作单次原生 solve latency，也不是云传输或训练端到端耗时。

这次实际回执关闭了一个具体缺口：对具有可验证规范坐标关系、且每片满足受限 SDD 门的这组真实统计量，不再需要 native 接收行见证，也能保持原整数残差保证并生成同一个候选。SDD 的不完备性、有限整数样本联合可实现性、恶意数据来源、统计量隐私、真实 owner 的输入域和全 LLM 训练质效，仍按执行前审阅明确限定，没有被这次通过结果自动解决。
