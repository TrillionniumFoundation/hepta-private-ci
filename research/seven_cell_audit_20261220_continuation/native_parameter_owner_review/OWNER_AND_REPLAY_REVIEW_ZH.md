# Native 参数 owner：V2 独立只读复核与 V1/V2 重放对照

结论：**PASS**。在固定 HIA 前向库与真实 HIA wide-LS 返回的系数下，三个预定案例分别实际走通 ADOPT、HOLD、NoUpdate；旧/新 timed 请求的版本与状态经过真实不同 Linux 进程恢复，12 份完整 retry 与原 SQLite receipt 逐对象相同，retry 没有新增 native 调用。这个结论来自已封存 JSON 和真实 SQLite 的独立复核，不通过重新运行模型或生成新目标取得。

V2 发布 commit 为 `30d00ade84462b19200f2ec41bda1b98b1947355`。本复核器只用标准库，未 import 科学实现、未加载 HIA 库。它核对 113 文件源码映射；第一项复核读取 158 份科学工件，第二项对照读取两轮共 301 份工件，读前/读后 SHA 均未变化。原 V1 的失败、全部成本、源码与数据保持原样。

## 1. 当前闭合的接口与状态边界

| 案例 | native 返回 Q8 [L,O] | 实际 owner 分支 | 管理 generation/epoch | 消费训练观察 | 冷后未消费 source / candidate | 完整 retry |
|---|---|---|---:|---:|---:|---:|
| adopt | [192, 128] | ADOPT | 1 | 64 | 2 / 2 | 4 |
| hold-shift | [512, -768] | HOLD | 0 | 0 | 68 / 0 | 4 |
| no-information | 无候选 | NoUpdate | 0 | 0 | 68 / 0 | 4 |

每案准备阶段的 64 条原始 teacher H/Z/T/U 都实际存在训练请求 payload 中，并与 64 条原 committed step 的原始 payload/receipt 字节、时钟、cursor、source identity、exact-set manifest 及 native LS source buffer 一致。每案真实 owner intents 数量为 64→66→68；这两次新增分别是旧/新请求 warm forward 与冷恢复后下一 timed step。ADOPT 仅消费既定 64 条，旧请求仍绑定 source；新请求绑定 candidate。HOLD 与 NoUpdate 保留 source、epoch/generation 和原观察。管理状态在采纳时按现有规则 reset，不宣称迁移了 live hidden state。

实际保存的 admission 拒绝回执共 5 份：ADOPT 的缺 qualification / 错误 EVAL pin 两份，以及 HOLD 的同两份加真实质量拒绝一份。逐份核对其完整 owner 状态摘要和 native 计数前后相同。NoUpdate 没有伪造 candidate，也不把它冒充 qualification 拒绝。

原 sealed EVAL 的数值为：ADOPT source MSE 0.36465744037025116，candidate MSE 0；HOLD-shift source MSE 0，candidate MSE 0.5583360087600311；NoUpdate 没有 candidate。每案评价为 8 个 reset 序列×16 步、256 个坐标。HOLD-shift 的评价 teacher 预先固定为 source，本来就是失败分支功能夹具；ADOPT 属已知有限模型族的正控制。NoUpdate 不计作预测改善。独立 Fraction 数学 oracle 属另一份复核，本报告不把已知生成模型上的零误差推广为现实任务泛化。

## 2. V1 失败如何保留，V2 修复验证了什么

V1 冷阶段在任一 cold case 启动前失败，实际新增 forward/LS/目标均为零。四次独立工具执行只保留 PID=2，没有保存 namespace/starttime，所以不能事后补认缺失的内核身份。V2 没有接续这份缺身份的 admission；它以新 source capsule、新输出目录完整重放原协议。

V2 实际 admission 的 PID namespace inode 为 4026533216、starttime 为 1979268 ticks；cold 分别为 4026533312、1986885 ticks。两者 PID 都为 2，boot_id 和 namespace device 一致。启动前、结束时、每个 case、外部 admission/cold pin 的完整身份互相一致，因此不同内核生命周期的判断无需伪造 PID 或使用 nonce。实际四阶段的内核身份也各不相同。身份保证依赖可信 Linux procfs，不能当作对宿主的独立认证。

## 3. 确定性重放与全部已记录科学成本

V1/V2 的数值协议、source 参数工件、192 行训练 H/Z/T/U、24 份评价目标、native LS 的前后全部 buffer 与候选系数均一致；640 条评价预测、SSE 和原固定决定也一致。候选 lineage 绑定真实 owner receipt，重复执行的测得成本可令工件身份改变；实际系数与预测并未因此改变。

| 成本 | V1（含冷失败） | V2 | 合计 |
|---|---:|---:|---:|
| BE native 调用 | 838 | 844 | 1682 |
| LS native 调用 | 3 | 3 | 6 |
| 目标计算次数 | 576 | 576 | 1152 |
| BE native ns | 121379038 | 129899971 | 251279009 |
| LS native ns | 2123767 | 7209817 | 9333584 |
| 各阶段 wall 秒之和 | 90.28007022599559 | 97.073173761004 | 187.3532439869996 |
| 各阶段 process CPU 秒之和 | 24.773982265 | 28.603495248999998 | 53.377477514 |

这些 wall 是实际科学进程时长之和，含 owner IO/源校验/失败过程；不包括阶段间人工编排、发布和归档等待。native ns 是其子集，不能当作整个方案成本或作统计性能比较。唯一 case/role/episode/step 目标标识仍只有 576；序列内各步不冒充独立样本，V2 不是新增独立确认。

两项只读复核另耗 wall 共 5.217472757 秒，子进程 user CPU 1.086722000 秒、system CPU 0.463847000 秒；新增 model/native/target 为零。磁盘满曾使未执行 checker 草稿截断、一次比较启动在创建输出目录时失败；残件与日志保留。该 setup 失败发生在计时器/子进程创建前，未测得 CPU 不补造，也没有因此重跑科学实验。

## 4. 仍然不由本结果覆盖的事项

只有 PRED 实例在此夹具中执行真实 HIA 参数与时序前向，其他六职责是冻结占位。本结果不证明七种学习能力、Rust Agentd 产品接线、自主 RSI、非已知模型族学习、一般漂移识别或跨版本流状态迁移。它关闭的是参数工件→真实 owner 观察→实际 native 拟合→独立封存 EVAL→真实采纳/拒绝/无更新→旧新请求冷恢复的有限功能闭环。

同 source、同未消费观察在 NoUpdate/HOLD 后再次触发拟合的去重机制不在这份协议内，正在作为下一独立开发切片审查；本次不悄悄修改 C 源或既有结果来补该行为。

## 5. 原始证据与固定 SHA

| 证据 | 路径 | SHA256 |
|---|---|---|
| root_final_pins | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner/loop-result-v2/ROOT_FINAL_PINS.json` | `ea3a2c0d2e3a83d03f9d405214434460352211fbb01c4ea2ccd54426bb034e76` |
| source_manifest_v2 | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner/loop-source-v2/SOURCE_MANIFEST.json` | `79e0fa0672b32dd9e943b8f21d5ed9e01c75045ab75d1df5fa8781eb78f98f05` |
| owner_result | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/owner-check-v2-run1/result/RESULT.json` | `81a97c1fb63320110841a0fb27e531908393b47e672a483ac86b531aab8a62cc` |
| owner_launch | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/owner-check-v2-run1/LAUNCH.json` | `82f20c64b75778582777081fe7b58f4c899b7a47a6a719d884b889655245eff7` |
| comparison_result | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/replay-comparison-v2-run2/result/RESULT.json` | `f8b76addac6e5788e30a223b316bb192aa8a150fe9c43c3beb19f77a6f77be4c` |
| comparison_launch | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/replay-comparison-v2-run2/LAUNCH.json` | `521e68356d1a4bdeee0e0e3206f81dcb0631798f598d1599b3ce01541ee26f90` |
| v1_cold_failure | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner/loop-result-v1/COLD_PROCESS.json` | `ded31f6d6d2b8c1b34c213bc2dceadf613e8a7f0f22280532f87125884f2fc77` |
| checker_ready_v2 | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/CHECKER_SOURCE_READY_V2.json` | `498651f33aaa386d45543539a043eab40d6b3c9224b51489e4363932e6650561` |
| checker_ready_v3 | `/workspace/scratch/1d6dbe589671/continuation_20261220/native_parameter_owner_review/CHECKER_SOURCE_READY_V3.json` | `fd43287345400df587c87002169262a72f97321032dff6d8ee03e051576982e8` |

复核脚本的旧 5 源快照保存在 `checker-source-v2/`，对应第一项 owner PASS；随后仅为尚未执行的 comparison 补合并两类 native_ns，见 CHECKER_SOURCE_READY_V3。所有原科学源码胶囊、原失败结果以及静态/存储失败均保留。
