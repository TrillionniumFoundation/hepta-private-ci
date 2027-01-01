# Phase B3 拒绝定位与静态 V2 交付

## 结论与范围

静态 V1 的首个完整门是真实编译失败；不能把旧 809f general Core 的接受当作 dc7 selfhost 资格。V2 通过第一次隔离真实 B3 编译，产出 62,272 B ELF 对象。本次只有一次 native compiler 调用，Phase 数值调用、Rust 调用、新任务 episode 都是零。完整 190 模块 + 两 platform 的构建、静态链接、safe bridge 数值和 owner 测试仍待后续门。

V1 源码、首门产物、原 compiler、远端 source/native-output 完全保留。本轮修改仅在独立 `hia_phase_impl_v2/hia_candidate`；未推送 GitHub。

## 可复核的根因

固定 Hepta commit 为 `dc7c2d68440cc030426054e19665b6f20a85290a`。`compiler_originals/tools/hia_selfhost_multi_results.py` 的 `read_result_types` 在读第四个结果时执行 `count >= 3` 拒绝；同文件 refusal 和 `tests/test_hia_selfhost_multi_results.py` 明确区分 general Core 可接受的四 scalar results 与此 selfhost 的三结果界。

首门 object source 为 37,409 B，SHA256 `cec595d75f4e74999d95a273db34ecaf151007d44211c65727ebe1f6d885b8e8`。原 receipt 的 offset 20366 落在 `full_normalize4` 第四返回类型，core_u32 `4294967295`，output 未写。固定 support JSON 同时声明 function/instruction results ≤ 3、参数 ≤ 16；没有修改这些限值。

## 展开合同与逐项对应

`static_phase_lowering.py` 只接收四份 hash-locked 生成材料恢复的固定六个函数（最外入口及五个 helper）；不修改通用 compiler。15 个 scalar/guard 与 V1 `f0` 全部逐字保留。

| 原函数 | 原 blocks | 实例数 | 保留原 blocks 总数 | 新 continuation |
| --- | ---: | ---: | ---: | ---: |
| phase_full_step | 7 | 1 | 7 | 0 |
| full_propagate4 | 11 | 2 | 22 | 2 |
| full_poisson4 | 4 | 2 | 8 | 2 |
| full_normalize4 | 1 | 7 | 7 | 7 |
| full_convolve4 | 1 | 4 | 4 | 4 |
| full_sensor4 | 3 | 2 | 6 | 2 |

因此新入口共有 54 个原块实例 + 17 个 continuation = 71 blocks。每个四返回 call 被替换为一次进入 callee CFG 的边；每条 return 进入单独 continuation。捕获值通过现有块参数复制关系做 must-alias 分析，已由原参数承载的值不重复追加；可写/只读 loan 在同一边上不重复传递。

`generation_attempt02/GENERATION_MANIFEST.json` 提供每个实例的原块→新块、参数 SSA/捕获映射。`SSA_MAPPING.jsonl` 完整列出 449 条原指令/终结符映射，其中 378 条普通指令逐条只重命名 SSA。`LOWERING_CORRESPONDENCE.json` 对照原函数行序、生成源真实行、callee/continuation 身份，全部相符。没有浮点 reassociation、新常数、clamp、第四分量重建、3+1 重算、参数或传感器顺序变更。

这个静态对应说明了改写范围；捕获/控制流的实际运行正确性仍须由后续实际数值与 owner 门确认，不能仅靠生成器自身检查宣称全面证明。

## 编译器限制与真实隔离结果

新源 54,770 B / 1,239 行，SHA256 `beac222d8b231031ab7fc416cda47fe6de993db3242737e38e7f34f5ae155676`。17 函数、172 总 blocks、860 条指令、最大函数参数 4、block/edge 参数 16、指令参数 4、函数/指令结果 1、SSA index 1007。`LOWERING_BLOCK_SUMMARY.json` 保留精确清点。

冻结 `HIA_CANDIDATE_FREEZE_V2.json` SHA256 `6f9571b2f7c0eac1d29c6173609424bfe4198b4ef1f09eb813601f4d9304e757`；它在首次 native 调用前生成。隔离命令及所有输入另由 `DIAGNOSTIC_INPUT_LOCK.json` 固定，SHA256 `61c074c25e555be5187e1c6469341fdb7dc8ee7d9f0bb2355b8569f75adbb3ef`。

诊断使用首门真实 B3 image `515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`，在当前 x86_64 容器调用固定 dc7 原 `compile_stage` 和 stdlib-only child。它保持 CPU 10 秒、AS 256 MiB、stack 8 MiB、source/output/workspace 各 1 MiB 与墙钟 20 秒约束。没有导入 Python HIA parser/emitter 生成后继。

隔离首调用 exit 0，core_u32 62272、ABI status 0；native 编译耗时 126,335,897 ns，runner 0.238203399 秒。产出对象 SHA256 `f29e9cce18e1f90056aef6bae98244f75dfba16102b6562a57a3fc3bb721d8b1`。完整原 1 MiB output、receipt、stdout/stderr、输入前后身份、对象及 manifest 均在 `isolated_b3_attempt01/`。冻结输入全部未变；RESULT SHA256 `812322b13be64f2c99840abc96bf5ddaf035a827b90c83192f84da697100d30f`。

## 接线与发布范围

ABI 继续是 200 B source、72 B output、空 workspace、17 个真实 F32 参数、两 sensor、成功 72 和原错误映射。f0 逐字不变，因此本次不要求 Rust ABI 修改。静态归档变化应由现有新 backend 的实际 build seal 绑定；不允许沿旧 backend 身份复用状态。

候选五文件清单和各 SHA 在冻结 manifest；`v1_to_v2.patch` 仅比较两版候选。可先提交生成器 154 行、lowering 233 行和 ABI 67 行（合计 454 行）的可审语义材料；完整 1,239 行 HIA 为确定性机械生成物，依据既有 AGENTS 机械变更例外独立发布，随后或同时登记相同 lock 小差分。无需压缩代码、拆成无效函数或以归档代替可读生产源。何时发布由完整后续门决定。
