# 实际peer统计到原生Q24候选：row-witness一致性资格

固定commit为`936a122c9ee85e34fbc6c1125b38578f52d4b198`，tree为`d0c3c6c08732936fa862187f53a2954d7d116a4f`。实际验证在ROG的新隔离worktree执行；原先保存box格式改动的旧worktree未修改。该资格使用完整合成行见证调用既有`HeadStatisticsV1::from_rows`，逐整数核对实际peer canonical moments，再调用已实现的ridge候选求解器及原生consumer。它与先前三阶段stats-only peer运输实验分开，不宣称原生stats-only导入已经实现。

## 实际验证顺序

| 操作 | 实际结果 | 时间与范围 |
| --- | --- | --- |
| cargo build -p codex-hepta-neuron --example head_ridge_compile | exit0 | 4.686538秒；固定原源码编译 |
| 首次just test启动 | exit1；0个测试开始 | 新sparse worktree遗漏同commit scripts/just-shell.py，原始失败保留 |
| 补检出同commit scripts目录 | exit0；源码/fixture不变 | 只修本worktree检出范围，不重build、不改锁或测试门槛 |
| just test -p codex-hepta-neuron | exit0 | 327 passed、0 skipped、6 binaries；nextest6.742秒，命令12.013054秒 |
| 冻结native_conformance.py run，3份fixture | exit0，passed=true | 命令0.075611秒；资格内部0.037305秒，包含3次binary调用及精确验证 |
| just fix -p codex-hepta-neuron --example head_ridge_compile | exit0 | 7.819135秒 |
| just fmt --base ae0650a6db596feb730a5120638e37bd91287969 | exit0 | 0.098087秒；随后未重测或重执行 |

工具链为Rust/Cargo1.96.0、cargo-nextest0.9.111、just1.58.0。原日志中的nextest配置键、未使用imbl patch及package metadata警告全部保留，没有把这些警告转换为失败或删除。

## 三份固定fixture与25项检查

baseline输入162,125B，SHA256 `0447f369153a3111f84a60a5c28a3e2b56a282e859e0e5e98b1beb6debd01307`，native返回0。绑定Gram被破坏的fixture返回1且保留row-witness不符错误；零delta budget fixture返回1且保留TrustRegion拒绝。这两个非零退出是冻结协议要求的拒绝证据，不是被忽略的运行失败。

25项资格检查全部true，涵盖实际packet/common来源绑定、canonical Gram/RHS整数一致、contract/objective/prior/statistics digest、候选参数digest、精确normal residual、向外取整误差界、精确delta及固定预算、参数范围、未改的非action通道、原生consumer输出与digest，以及无候选安装/动作执行。6个probe经原consumer求值，1个宽域probe被原consumer拒绝。

实际binary SHA256为`0176139d9085e58df9c29d8fe28bf0114ef9849b8150b5ebd8b64799bc969cec`。实际candidate head digest为`8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`；这是原生Q24候选，不把它与先前有理数peer candidate的序列化digest混为一谈。最大normal residual为`52565451900715008`（Q72整数），统一per-action误差上界为`36`（Q24 word单位），delta平方为`312585986475541`（Q48整数）。精确Fraction对照分别验证三action的系数误差在其32、32、36的整数界内；没有用浮点余量替代该整数误差上界。

## 编译前与格式化后源码

编译和实际fixture执行使用10,645B的example，SHA256 `316cc7994e70c14d5d16658f7e1de222f75492bc0cd94913ce67bb97a8876ce9`；qualifier为21,330B，SHA256 `1191f7dfff4c452622b0297b6ee559bd2cc42d2d4fac1b4cb2faab1bba0ddf07`。

fix/fmt补丁只涉及该example，6,964B，SHA256 `8bafcf496804fe33cce186ead8953c17f4aab49d74fb8b39f24d8b2b279004ab`。逐hunk审阅为链式调用、closure及println/json宏的排版和尾逗号；未见逻辑变化，clippy日志未报告自动修正项。实际ROG格式化后文件10,926B、SHA256 `1547f061e30c6ceabedd51ac2fbe7cfb8067384d8e136e327ddd70867ccb5d3f`，与root应用补丁后逐字节一致。格式化后没有重复测试或执行；二进制执行证据继续绑定原编译源，见`SOURCE_STAGE_ATTESTATION.json`。

## 原始证据

`attempt1/`保留33成员的原bundle、manifest、解压原件和durable failed状态，包含成功build及just启动前环境失败。`attempt2/`保留26成员的原bundle、manifest、解压原件、独立本地校验和durable succeeded状态。两个archive及每个成员均核对bytes/SHA256。

主要结果在`attempt2/extracted/conformance-results/results.json`，其旁边保留3份fixture的原stdout/stderr。`VALIDATION.json`汇总实际步骤，`936a-fix-fmt.patch`为待集成/已由root审阅的补丁，`formatted-example.rs.txt`保留只读取回的格式化后文件。原archive与历史源字节未改变；Git证据的可读源副本可使用.rs.txt别名，避免后续格式化工具修改历史字节。

这项资格关闭的是实际peer moments、行见证、原生求解器与consumer之间的有限一致性检查。它没有进行模型安装、学习编码器、真实任务质量测量或大模型全参数训练，也未把后续尚未冻结的SDD stats-only导入代码计入本次结果。
