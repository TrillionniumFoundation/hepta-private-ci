# 27/28 维增长模型的完整运行接线与实际资格

本轮将此前仅 CPU 扩展和 HIA 读出资格的真实增长权重，接入了原始 Event/Metadata、有状态 HIA、真实 SharedEncoderOwner、11 个真实 CellHead、独立持久 witness 与新进程恢复。随后在 Pocket4 AMD Radeon 890M 重新执行原 26 维前后模型及 27/28 维增长模型的完整 GPU 推理，并完成一个由真实宿主时间戳驱动的隔离桌面任务。所有阶段为零 optimizer、零 backward；GPU 仅作推理。

这些结果闭合本目录声明的增长运行接线。生产 sealed kernel、生产 CellOwnerJournal、构造候选采用和 Agentd 生命周期属于其他独立变更，本目录不把研究外层 owner 当作生产采用。

## 1. 实际改动

`provider.py` 定义独立、版本化的 Metadata envelope、provider 身份和三个 profile。`legacy-v3` 必须没有新增字段，新增坐标恒为 +0；`timestamped-v1` 使用 `age > 2`；`timed-action-v1` 再使用 `cost > remaining`。非法 profile、隐藏 legacy 字段、错误 provider 和不一致的宿主时钟派生值均拒绝。秒数按 binary64 合同解释，未假称 HIA 已计算这些谓词。

`runtime.py` 将三种宽度绑定到不同 feature schema、runtime model 和 encoder generation：26/27/28 维对应 1/2/3；它们不是权重编辑 generation。基础 StemCell 的 generation 仍为已保存父模型的 2。编码器摘要同时绑定运行实现摘要、provider、模型、schema 和原始输入帧合同。保存状态包括模型、schema、encoder generation/digest、scope、完整基础状态和内容摘要。

`export_heads.py` 从实际已保存的 11×4×D 权重导出 11 份真实 CellHead 定义。每个 head 包含原角色四行，以及共享 Value[0] 和原始 uncertainty 两个辅助行；每份定义按真实生产格式计算 canonical digest。11 个细胞读同一个共享特征批次，角色仍是本模型的有限数值读出，没有通用语义角色校准的声明。

Rust harness 使用未修改的真实 SharedEncoderOwnerV1、CellHeadV1 和 FileAnchorWitnessStore。输入向量是 Event+Metadata 原始 JSON 的 UTF-8 字节乘以 65,536，属于无损传输帧，**不是预计算特征**。开放 driver 在冷 Python 进程中检验源码、模型、schema 与状态，恢复完整状态后才消费新的原始事件。

## 2. 权重和身份

全部增长权重直接复制自上一轮已保存文件，没有再求解或编辑权重：

| 宽度 | 来源模型 ID | 权重文件 SHA256 |
|---|---|---|
| 26 | `4b05deb1f1babdd4f7cb06c2ddcbca160cbf4e7636df0870d9751d7a84d3558e` | `0d6ff3eb4c07402b01c848a5d8adfe2a437e07cf54645a4974357b68ab709625` |
| 27 | `0dbb156a85f852cb616c3441d09708a08e18c8ff5959b8318a4ce93896c16359` | `480f42169b1a5764ab01a9d0fe5363157a7438f0c3b431ddfcbee253b6958229` |
| 28 | `d1e0fa12c66cece920d65d3ad3ac3fba67839ee66b992a00163be716a2f1a9c0` | `72664bc62ebea1e37dcc464d902ce18c6751cdf2310e69683ce65530b42a43c1` |

HIA runtime 的 27 维 ID 为 `ba2bea317bbc7114e3ab8c73c081031d1055126159e42c54cadacbbd6be04f03`，28 维为 `188afbbd93997b32e5726a2b83f76c903d09ea3b43b2dec5d1f8813bd428adbd`。它们与 CPU 来源 ID 分开记录，未转借另一 arithmetic 的资格。

使用原 HIA ELF：`7ced68bc184b54839708d65b471b3f003ce2a3efc637ef14469635bed77be529`。原 17 个冻结 Python 源码及原模型文件摘要未变。

## 3. 全部原始事件运行与冷恢复

协议在计算前固定为 `run_v1/PROTOCOL.json`，摘要 `f1ea977c5a5ca80a318aa00ab8c829849a82c3a2041677dc0028eddce30c86b6`。实际绑定清单摘要为 `857b467c07132021431d11c37ad97308fe76b638fcc7e54e4919f786415d4ec4`。

| 项目 | 实际结果 |
|---|---:|
| 独立持久分区 | 297 |
| 原始 Event/Metadata 推进 | 594 |
| 真实 SharedEncoderOwner driver 调用 | 594，每批 11 个 cell ID |
| 真实 CellHead evaluate | 6,534 |
| CellHead 整数输出独立比较 | 39,204，最大整数误差 0 |
| 原始 44 行模型读出数值 | 26,136 项，另与 HIA 和 CPU 对比 |
| 实际 HIA renewal / lowpass / dense | 594 / 7,128 / 1,134 |
| 两进程恢复对不中断参考 | 完整状态、特征和读出逐位相同 |
| reset 反事实与正确续算不同 | 297 / 297 |
| 最大 feature 对 float64 误差 | `1.9501874398697439e-7`，预算 `3e-6` |
| 最大 head 对 float64 误差 | `1.7780104244469186e-7`，预算 `4e-5` |

扩展模型每步实际执行一次基础 26 维 readout 作为同状态反事实，再执行完整 27/28 维 readout；因此 dense 次数不是事件数。HIA 负责 renewal、十二个 lowpass 和完整定点读出，解析通道系数、指数和 metadata 谓词由宿主计算。不能称整个数值过程均已进入 HIA。

每个新状态先以不可变文件写入并 fsync，checkpoint 绑定前驱 anchor、输入/特征摘要、状态内容及模型/schema。真实 witness CAS 成功后才返回 ACK。第二阶段以第一阶段结果的独立摘要和保留的各分区 ACK 恢复，两个阶段 PID 为 2 和 6。参考计算在两阶段后新算，额外执行 891 renewal、10,692 lowpass、1,701 dense；这些不计入 594 次实际 owner 事件。

本研究外层 owner 未证明生产 journal 的 lost-ACK reconciliation、torn-write repair、跨机器 fencing 或生产 cutover。

## 4. 保持、迁移和计量

三代共用 27 个旧协议案例，两个扩展各保留全部 54 个旧域事件的旧特征、44 行输出和动作。保持条件是旧状态生成器相同、权重前缀逐字节不变，且旧接口新增坐标严格为零。CPU 和 GPU 对零支持域保留原 26 维归约路径；HIA 整数全宽读出也实际相等。该结论依赖相同外生事件历史；动作改变环境后的闭环轨迹不能自动推导相同。

迁移检查实际执行 26→27→28 两次显式提升，复制完整物理状态并绑定精确前驱；随后旧 26 和旧 27 请求仍分别按原 generation 和原 head 继续。五个实际事件均通过，并与新算不中断 HIA 参考相同。这验证版本路由和研究状态迁移，未宣称生产 current 指针或 lifecycle adoption 已完成。

12 个拒绝例覆盖错误 generation、encoder、输入摘要、provider，旧 profile 隐藏字段、不支持 profile、旧 anchor、witness scope、跳过前驱、旧 state 直接交新模型、错误 state 内容摘要和错误 state scope。三个请求绑定错误在 driver 前拒绝；实际 worker 拒绝例的 renewal/lowpass/dense 调用全为 0。

分母必须分开：27 个旧案例、两条人工规则、48 个 freshness 网格配置、72 个 timing 网格配置、48 个 affordable 配置。它们重复分配到版本/分区后形成 297 分区，不能说是 297 个独立语义任务。freshness 的 48 配置只有 24 种终态特征，timing 的 72 配置只有 6 种终态特征。

同信息直接规则实际运行后，与全部 594 次模型动作相同。本轮证据不支持权重实现优于两条 if 规则；它支持参数增长、接口保持和完整运行接入。

## 5. 完整 GPU 推理

Pocket4 新任务 `1a2c26d629d-49c7-178fd` 终态 succeeded、退出 0，完整输出持久。实际设备 AMD Radeon 890M Graphics，Torch `2.13.0+rocm7.14.0`，HIP `7.14.60850`。

原 before/after 26 维各 27 案×2 event，分别重新跑 float64/float32，数值和 CPU 动作均通过。before 对后加规则的最终目标仍只有 18/27，按原协议单独报告，没有改成全目标通过。

| 增长模型 | 每 dtype 配置 / 事件 | F64 最大 head 误差 | F32 最大 head 误差 | CPU 动作 |
|---|---:|---:|---:|---:|
| 27 维 | 75 / 150 | `4.440892098500626e-16` | `1.1032179469960823e-7` | 两 dtype 均 150/150 |
| 28 维 | 195 / 390 | `4.440892098500626e-16` | `1.1032179469960823e-7` | 两 dtype 均 390/390 |

预算在运行前固定为 F64 `1e-10`、F32 `3e-5`；最大 F32 clock 误差 `1.5258789076710855e-6`。解析通道、物理动力学、多时间尺度 memory、增长谓词、所有 head 和动作均在 GPU 张量上执行。metadata 使用 GPU float64 保持原秒数合同，另验证 age=2 和 cost=remaining 的前一/相等/后一 binary64 值，共九个边界配置全等。

所有运行都在 inference_mode 中，未出现 requires_grad、grad_fn 或 backward，实际权重前后相同。GPU 读出保留基础归约后按零支持掩码追加两列，避免扩宽归约改变旧域数值路径。这里没有 GPU 训练、吞吐基准或通用任务能力结论。

`run_v1/GPU_RESULT.json` 摘要：`824738de649b45d608f40e37e5d32259fb9a66fc581d4feaccf73033322c559a`。

## 6. 实际宿主时间与独立桌面收据

新 Xvfb 任务使用真实 28 维 timing 权重，动作顺序为 WAIT→OBSERVE→ACT。观察年龄来自独立 Tk 进程的 ready/observe acknowledgment `monotonic_ns` 与同主机 provider 的新采样，不从期望动作标签、截图或外部伪造年龄反推。风险/不确定性等其他信号仍来自明确测试 schema，不冒称视觉理解。

第一份宿主预算只给 0.25 秒，声明的完整 focus/type/submit/receipt 合同为 5 秒，所以模型 WAIT；随后实验者明确授予新 20 秒期限，模型对仍然过期的观察输出 OBSERVE；Tk 实际检查存在/空值并返回新时间戳后，模型输出 ACT。host 以剩余整体期限约束实际命令和确认等待。这是声明并强制的运行合同，不是从模型学得的耗时预测或形式化 WCET 证明。

| 步骤 | age 相对 2 秒阈值的原始 ns 间隔 | remaining−5秒（ns） | Decision 分数间隔 |
|---|---:|---:|---:|
| WAIT | +54,812,318 | −4,750,013,766 | 2.6999999881 |
| OBSERVE | +62,088,289 | +14,999,992,946 | 0.9358037114 |
| ACT | −1,998,091,857 | +14,985,745,804 | 0.3647003174 |

三条真实 xdotool 命令全部退出 0，独立 GUI 收到 `hepta growth clock verified` 和 28 个按键事件，末尾 Return，显示 Verified。全部动作及收据耗时 `0.167472355` 秒，低于声明的 5 秒。HIA 实际执行 renewal 3、lowpass 36、dense 6。独立复核从 raw timestamps 重建三次谓词、从真实权重和 feature 重算全部 132 个整数输出及分数间隔，完全一致。

最终 job `1a2c2738fdd-49c7-179d6` succeeded、退出 0、完整且持久。截图 SHA256 为 `e99bf6f9426b459fe913d0acabe991aec7baa83af6a7f1011f795a077ad4a594`。它只是一项真实隔离 GUI 任务、两条人工规则，不是手机、通用桌面 Agent 或多模态 foundation 能力。

首次桌面 job `1a2c26e03a9-49c7-1790d` 在 GUI ready 前超时，没有执行模型 step 或键鼠 effect。原子进程管道没有留下可确定根因的日志；后续增加持久子进程 stdout/stderr 与早退出检测，在全新目录重跑通过，未放宽八秒 ready 或五秒动作合同。失败回执保留，不计入成功任务。

## 7. 开发错误、构建和交付

第一次无 Cargo.lock 的离线解析被真实 cache 中已 yank 的 serde 1.0.229 拒绝；复用此前真实依赖锁，更新研究包条目后编译成功，最终 `cargo build --locked --offline` 通过。没有 stub dependency，也没有直接运行 cargo test。

sealed-kernel 夹具初版错误地对 renewal 系数使用 nearest-even；冻结 native 实际使用 floor。这个错误只在开发夹具导出器，不影响 594 次真实模型运行。修正版 18 步原顺序重跑，468 项 native 输入/输出摘要及整数转移全部相符。完整 594 步另从实际事件、前状态和原生日志重建并核对 15,444 项摘要，再提供给另一个生产 kernel 接线任务。初版文件保留为不合格开发证据，不可作为通过基准。

公开交付由 `PUBLIC_FILES.json` 逐项列出；不得递归打包原 owner/private、任何密钥/seed、Cargo cache 或目标目录。所有状态与 native 日志均按实际回执路径逐项复制至公开 evidence。主代理统一 Git 集成、审阅与 Library 交付。
