# PhaseBelief 接入原 CellKernel 与 typed journal：实际结果

日期：2027-01-01（America/New_York）。本切片源码已分两阶段推入 main：`a0c800c1`、`e367716b`。发布字节与 `TESTED_MANIFEST.json` 完全一致。

**新基线项目测试为 503 通过、零失败、1 项默认跳过。** 新基线 `just fix`／`just fmt` 的发起工具返回非 JSON 错误，远端作业身份正在核对；本记录不把未知结果记为格式检查通过。旧基线已有格式通过记录，但不替代新基线结果。

## 1. 已接通的实际链路

实际 F32 参数 JSON → `PhaseBeliefConfigV1` → sealed `CellKernelV1` → 完整四相 checkpoint → Prediction/Predictor role → 既有 `CellOwnerJournalV1`、真实文件及独立 witness → 普通提交和恢复。

新 profile 固定两个传感器：一个 rate 加 `2×2×4` 个发射元素，共 **17 个 F32**。资格 fixture 的 rate 为 1.25，两个准确率为实际 F32 的 0.62、0.93，输出 horizon 为 300,000 微秒。这与原三传感器、rate=1、25 F32 的 12,000 轨迹实验不同；不继承其任务分数。

内部保存全部四个 F64 概率的位模式，Q24 仅用于输出投影。第一个事件锚定均匀先验及物理时间；后继事件先以整数微秒求差，再推进相位并消费同刻观测。forecast 作用于副本，不把未来状态写回 observation-time checkpoint。

纯数值 step 使用正 Poisson32 残基、最多七次循环卷积平方和固定归一化顺序，不调用外部模型、设备或时钟。`a>=40` 分支的实数混合误差与完整浮点轨迹误差分别处理；跨平台逐位等同并未由本片证明。

## 2. 新主线的实际验证

测试基线为 `80601ec0b78f20a5d7840229eb6505c131a1ab12` 加冻结补丁。发布前再次比较到父提交 `e9f798dd`：87 个路径变化均在研究／工具目录，没有修改 crate 或依赖源码；lib、BUILD、journal 测试注册的三个 Git 预像也逐项一致。

执行命令为 `just test -p codex-hepta-neuron`，沿仓库默认 nextest 配方，不直接调用 `cargo test`。原日志终态：

| 项目 | 实际结果 |
|---|---:|
| 项目命令退出码 | 0 |
| 实际执行／通过／失败 | 503／503／0 |
| 默认跳过 | 1 |
| 测试 binaries | 8 |
| 新 Phase 测试 | 6，全部通过 |
| 命令墙钟 | 15.565889689 秒 |
| nextest summary 区间 | 6.893 秒 |

唯一 skip 是既有 `saved_e64_unit_words_pass_existing_stem_and_one_shared_call_per_packet`。固定源码明确 `#[ignore]`，要求原 E64 私密 ZIP fixture 及已接受的完整 SHA256；它不是新增 Phase 测试，本轮没有启用或改动该规则。[原 skip 定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/80601ec0b78f20a5d7840229eb6505c131a1ab12/codex-rs/hepta-neuron/src/multimodal_f32_e64_tests.rs)

第一次新基线构建因一个 HIA 原始 include 尚未材料化而 exit 101。随后统一检索三个 include 宏，从同一固定 HEAD 补齐 18 份缺失原件；没有改科学逻辑、删测试或降低阈值。失败原日志保留，503 是补齐后的独立执行结果。

## 3. 六项新增测试实际覆盖什么

| 范围 | 核对内容 |
|---|---|
| 独立数学序列 | 七事件 SciPy `expm` fixture；大绝对微秒时刻、1 微秒差、同刻两路观测、缺失、cutoff 和完整 p4 |
| 状态与预测 | 相同当前符号、不同相位年龄导致不同未来；forecast 不推进持久状态 |
| 参数与来源 | 实际极端合法 F32、非法权重、时钟、损坏状态和身份拒绝 |
| 原文件 journal | 完整 p4 含低于 Q24 的残余，drop/reopen 后整对象相等，继续执行与不中断路径相等 |
| 原操作去重 | 已提交请求返回原回执，不再编码或外部推理；真实状态序列保持 |
| 实质权重编辑 | 改 rate 后不能重贴身份打开旧日志，原 journal／witness 字节保持 |

这里的冷恢复是**同一测试进程中丢弃 owner 后重新打开真实文件**，不是新操作系统进程重启。原 CJ03 保存事件、回执和 checkpoint 摘要，再执行同一纯 kernel 重建完整 p4；本片没有在 CJ03 中新增原始四概率 snapshot 数组。

## 4. 可复用边界与仍需接线的部分

本切片复用原 owner 的锁、witness、frontier、角色、回执与确定重放；没有建立另一套研究 owner，也没有修改普通 CJ03 帧格式。`lib.rs` 与 journal 注册分别只增加三行，BUILD 只新增真实数值 fixture，原主线多模态和 HIA fixture 注册均保留，Cargo 依赖未改。

当前 transport 和 calibration 仍是明确的测试 fixture。真实 daemon 准入、参数 CAS/profile loader、实际时钟来源、经验校准、Phase 待定推理 readback、新 OS 进程恢复、warm clone、权重采用和设备消费需要各自实现及验证。源码中的 `runtime_digest` 和 `clock_epoch` 是需要宿主认证的绑定，解析器不自行证明其来源。

这段 Rust profile 没有调用 HIA 后端。完整 HIA 数值步和生产 owner 的原生接线属于另外的阶段；不能把已有 HIA 标量对照或这次 Rust 测试计为完整 HIA 生产系统。

## 5. 结果和源身份

- [机器结果及范围](evidence/rust_phase_v1/RESULT.json)
- [七份实际测试源码清单](evidence/rust_phase_v1/TESTED_MANIFEST.json)
- [完整测试输出](evidence/rust_phase_v1/crate_v2.stderr.public.log)
- [命令及材料化记录](evidence/rust_phase_v1/crate_v2.stdout.public.log)

公开日志仅将私有绝对 checkout 和 just 路径替换为占位路径；所有测试行、警告、结果和耗时保持。机器结果同时保存原始日志与公开日志的 SHA256，原始文件另行保留。

核心源码 SHA256 为 `e8f2868833263e8c709b769dcce47b31a55ca852255a92767c23114b29e410c6`；参数 JSON 为 `238dbd13f52faa94295f53cbb07bba3754614f5d297903badf8b01ee503ebf4a`。旧 `7ef551bb` 上的 426/426 是历史验证，当前 503 项结果独立绑定新基线。
