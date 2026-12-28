# same_point V1R1 独立源码审阅

## 结论与准确范围

**ADMIT_SOURCE_ONLY_CONDITIONAL。** 对本次十个调用者模块的完整源码、所列继承接口、V1→V1R1 差分、完整源清单/归档及固定调用关系，未发现仍需修改冻结源码的确定阻断。这个结论允许 root 在真实前置原件齐全后采用此源；不是 F、N2、R 或训练结果已通过。

最终来源是 `ndu_encoder_gc_same_point_v1r1`：MF 108193 B / `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`；SOURCE_ORIGINALS.zip 3747525 B / `cd99097dc19826c4a367c41e6190eba324b5faa730299719ba9aa86bdd878a5c`。原 V1 MF `bb12fbb200c09b80db8fca4c0b2183a003e97d4d706e5c1669b2976ecdc8c516` 未改。

本次实际只执行了标准库元数据检查：**6053 项关系、504 payload、505 ZIP 成员、7941431 展开字节、251 个 AST/compile-only、零警告**；源 ZIP 的每个成员完整 CRC/SHA/EOF、原文件相等及 SOURCE_PACKET 的完整 base64 原字相等均通过。检查器自身耗时 4.567682768996747 秒，此数不是 NDU 运行耗时。没有导入候选模块、调用候选函数、native、模型、codec、FD、H 或 Git ref/index。

`READ_SCOPE.json` 区分十个新模块/文稿的全文语义阅读、继承接口的全文或局部复核，以及仅完整身份核验的历史文件；不把 251 AST 或 505 原字校验说成重新逐行审过全部历史算法。

## 修订与 Native R2 前置

对 V1 的 494 payload，**487 逐字不变，7 改动，10 新增来源/修订件**。独立生成的完整 unified diff 与作者 `provenance/V1_TO_V1R1.patch` 逐字相同。七处为两份说明、ROOT_BINDING 模板、STATIC_SOURCE_READBACK、NATIVE_WORKER_PREREQUISITE、`eg_contract.KEY`、`eg_worker_check.py`。

八个真正接线/执行模块均不变；contract 仅换独立 normal key；未被 NDU 主入口调用的 worker helper 已逐字等于 Native six V1R2 的 `qualify_worker.py`。其 Row B 为 `(.75,.25,-1,3,.25,.75)`，包括 q=`1-p` 的 binary64 原词门、p 闭区间、负/正两增量及 continuation 范围。旧 R1 非归一 Row B 的实际失败和先前源审漏域不能删除，也不能把这次修订写成旧源已成功。

另一个已完成的独立收据 `repo_audit_native_worker_six_peer_v1r2` 已对 root 保存的 job `1a2bc65180b-49c7-78b2` 原件做全 57 成员与 24 字段 F64→Fraction 交叉核，全部精确零差，6 命令/2 context/15 callback/49 record。此处只引用该已封窄资格；没有重跑，也不把两个标量例推广为任意实际 N2 参数成功。same_point 仍须由 `NATIVE_ADMISSION` 原件显式绑定这一个实际 binary/build/normal/资格来源。

## 两个 F 如何进入真正的 N2

`eg_sources.configure` 核自己的完整 MF，禁止额外 Python；同时核继承 hard-GC、Colab 数学参考和当前 desktop V2 的实际环境/入口。七个算法模块、九个 typed/helper 与 NDU boundary pins 必须原字等于冻结参考，实际 provider 的完整 MF 则从 ROOT_BINDING 与 F 原件取得。它不把参考 MF 当成本次实际运行身份。

`eg_public_checkpoint` 只消费原两已曝光 packet 的八个 observed 文件及完整 7039982 B checkpoint（SHA `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7`）。58 数组、原 23 块状态及 learned owner 恢复有完整读取/字节门；不读取旧 embedding 正文来充当新 F，也不重新初始化学习参数。旧 cohort 身份仍作为原样本/目标规则来源；新 F 的独立身份另行保留，不伪装为旧 embedding 身份。

`eg_forward_values.admit_pair` 对两个实际 F 的 42 captures / 44 frames / 2 events 完整 typed reader 输出做源、packet、journal、W、维数与原词关联。两份 F 各属于自己的 packet/session，且共享 W 必须完整原字相同。F32 unit 值提升为 F64 后，同时进入真实 root input 与 initial 两条 embedding 路径；不是只替换报告字段。已保存的 tower/tape 逐项关系使用原 `ep_readback` 规则，不启动 foundation forward。

正常请求、完整外档和实际准备环境的准入属于明确的 root 信任边界：`eg_admission` 保存 root 审阅原件，核其 input_identity 覆盖当前全部 binding，并要求两份 F 的 normal/archive/original、provider/env、资源、worker、same-key 历史已分别接受。它自身没有重复实现通用 normal/外档审核。模板中的 false/null 是待绑定门，不是通过占位符。

## 同图目标、硬终端与五列反向

两行各生成一个 root 与八个真实 paid child；共 18 个 bundle、72 个 payload。`gh_codec.emit_and_seal` 完整封存新生成图和 typed 读回之后，`Targets.release` 才读取三份原已曝光 exports。路径可以明确迁移，bytes/SHA 不可改；新的 72 门没有冒充旧双 endpoint/192 门。每行的实际四质量及 joint 由真实 emit/codec/reward 返回供给，不能从一个 joint 标量反推四质量。

**J 沿原 GC raw-log action/context CE、原 native C0 和原费用位置；H_T/H_I/H_A/H_V 各为新的 normalized event/action/context gross-quality CE，不内扣现金。** 各 paid terminal 的 terminal fee 在 C0 内，current fee 在原逆函数之后，dynamic-root 和 critic fee 在相应原层；Stop 用完整 static-total。该固定原价格图不是新的硬件计量器。

所有实际硬分数原词在本次反向被当作常量，provider 返回 `None` terminal derivative。因此这是条件 adjoint：保留 policy/event-law、父状态、状态依赖 ψ 以及通向 encoder 输入的实际链，但**不提供 hard codec 随输出变化的导数，也不保证参数更新后的硬值改善**。H 和 J 的标准化/费用区别不能通过名称消去。

`gc_reverse.consume` 对 J 的八个 native handle 各 VJP 一次；四个 H 的事件/动作/上下文反向共用真实前向图而不再创建 native handle。每行先设置 `center_reverse` 和真实 packet 身份；总和前清除 row 上下文。父 full-state、raw 与 post-tanh output 分别累计，共享 readout 每行每列只反向一次；input 与 initial 两条 embedding cotangent 相加。ψ 的 state 贡献已在 native 返回中进入父状态，coefficient bars 只作诊断，不再加第二次。

`ObservedCapture` 必须先获得原完整 ACK 才登记十个 common reverse 返回。`bind_columns` 核 row/column、run、phase、原 ACK、完整 value identity、global column row cotangent 和真实 F value-ticket，再逐 F64 字节核 seed。没有复制历史 seed、重新求一个旁支结果或再乘/除 context 权重。五列的参数矩阵和原返回仍全部在 Store；JSON result 只保留可运输标识/票据/描述。

## R 与共享参数求和的范围

N2 只输出十个 COTANGENT 原件与 `execution_authorized:false` replay 模板，不启动模型或 R。root 可先执行两行 J，再执行八个 H；每列/行必须独立 cwd/key，并消费对应 F 原 journal、report、ticket。F 不重算。

`eg_replay_sum.aggregate_column` 是保存数据消费 API，**该包未提供/运行它的独立 normal outer**。它以完整 R typed reader 29 captures/9 calls 关联已保存 seed、当前 W、F journal、point 和 gradient reference；真正外层 normal、来源批准、资源/保全回调仍由 caller 提供。两行 F32 W 梯度提升为 F64 后逐元素相加；全局 context 后验已进入行种子，所以不再除二。

F64→F32 seed 舍入、F32 局部 autograd 与原 F64 NDU 链的数制边界被明确保存。此源不声称一个跨进程的统一 IEEE 导数或原实数完整 encoder Jacobian。R 只涉及声明的 projection W，foundation/backbone 与 missing-embedding 参数训练仍未涵盖。

## 固定矩阵与保存/资源

以下计数由实际循环与 Capture label 逐项对应，而非只照作者表断言：

| 项目 | 固定声明 |
|---|---:|
| N2 / rows / root input / initial | 1 / 2 / 2 / 2 |
| common candidate / active child candidate / physical ticks | 8 / 16 / 256 |
| readout/head pairs / actor-feature / event-law | 18 / 16 / 16 |
| terminal / CE cells / raw CE / event-log rows | 18 / 47 / 94 / 8 |
| active candidate PB / child readout PB / physical trace PB | 80 / 80 / 80 |
| common candidate PB / root readout PB / initial PB / input PB | 40 / 10 / 10 / 10 |
| critic PB / event-law PB | 10 / 40 |
| HELLO / LIN / VJP / QUIT / native callback | 1 / 8 / 8 / 1 / 71 |
| hard bundle / reward / serialize / decode / visible | 18 / 18 / 72 / 152 / 144 |
| surrogate / proposal / FD / target-cache release | 0 / 0 / 0 / 1 |

CE 的 47 是 J 的两行 action 加 context 共 3，加每个 H 的 8 event + 2 action + 1 context 共 44。native callback 71 是 18 命令的 request/return 共 36，加 3 生命周期事件、8 个 scalar request/return 及 8 个 reverse request/return。decode 152 包括 8 个原 public 输入与新72 payload在 emit/readback 和评分中的144次解码。所有 future count 都要真实运行后比较 returned 与 durable 两计数，源码审阅不是这些调用已经发生。

NDU 本进程单 CPU、AS 3 GiB、CPU soft/hard 4200/4500 秒、work 3600 秒、closing 最多 900 秒，绝对上限 4500 秒；normal 4800 秒，进入前 free disk≥64 GiB。数学超时先武装同一个绝对 closing 截止再抛出；截止使用非零硬退出并清理已拥有 native 进程，不靠 finally 无限收尾。独立 F/R 使用自己的 16 GiB/1380 profile，不与此 AS 合并冒称 3 GiB 能跑 foundation。

保留继承 Store 的 24 GiB evidence、23 GiB raw、25 GiB ZIP、16384 captures/200000 files 门；正常结果还要求完整 typed/readback、完整 ZIP CRC/SHA/EOF、source before/after 与 native close 共同通过。发生失败保留已完成 ACK 与失败前缀，硬终止只保证先前已 durable 内容，不能承诺届时完整归档。资源值是实际强制门和声明矩阵；没有据源审声称未来峰值/运行时长已实测或必然足够。

## root 可采用的下一合法顺序

1. 按当前 desktop V2 原件确认 preparation 与两次 F；绑定两份完整 normal、外档和 typed reader 关系，保留失败历史。
2. 将新 worker R2 的真正 build/normal/49-record 原件作为独立 worker admission；采样本次 Python/NumPy/完整模块文件、磁盘和资源，而不是复用旧 ROG 环境 PASS。
3. 明确迁移八个已授权 observed、同字 checkpoint 和三份旧 exposed exports；填满新 ROOT_BINDING 与覆盖该 input_identity 的真实 ROOT_REVIEW。
4. root 唯一启动 `source/run_point_once.py` 新 key；运行完独立接受其完整 normal、Store/档案及十个票据，再派发明确列/行的 R。任何实际拒绝保持失败，不修改冻结源/门或换 key 重试。

本包没有模型更新、质量成功、自然四模态泛化或完整联合训练结论。它提供的是在这些实际前置满足后可执行、可保全的同点条件梯度接口。
