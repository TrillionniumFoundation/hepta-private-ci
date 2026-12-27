# 固定 main 0b508458：HCSN event / HIA phase 与 NDU 模态训练接线独立审阅

## 结论

这批主仓增量提供了可核实的两类进展：解析赋权的多层 HCSN event stem 有三档完整参数布局、有限前向资格和独立进程续接记录；三状态 moving-phase 子算子有真实 HIA Core、机器码、原生返回与完整保存轨迹。两者不是同一动力学，也不是当前四模态 NDU 的完整原生训练图。

本审没有发现所读保存结果的计数或身份矛盾。独立标准库读回通过 **2,024 项**文件身份、布局、原记录与保存标量检查；另把 phase 清单中的 **18 件原件**逐字核齐。全部 1,792 条已保存轨迹都检查了形状、整数域、margin 恒等式及其与保存汇总的关系。这个数字是审计检查数，不是新增科学试验数。没有重跑 forward、参考求根、native、模型、Rust、CI 或任何 H 作业。

当前可以复用具体数值实现和局部资格，不能复用它们来跳过输入语义、完整反向、精度转换、状态 owner 或任务收益的准入。当前 CPU-28/N7 冻结链不应被静默替换：本次两个固定 main 之间的 176 个路径变化全部位于 HCSN 研究目录，`codex-rs` 为零变化；新 event stem 的 32 维合成输入和七个坐标 probe，也没有提供与现有 768 维编码器／S400／四硬输出相同的语义合同。

## 1. 精确覆盖边界

本次比对的 main 是 `0b508458f7fa0d5b6ac3345eae5100e21929410f`，基线为 `c185339f0bdc1cfcd72ea3b63c2d217d32781984`。任务中的 `f62e010…` 是审计交付增量，不冒称 main 的对象身份。主仓路径清单共 22,030 项；基线 21,858 项。对完整叶清单重新构造 Git 树后，分别得到原树 `19cae9330095927a5b87c899fd771af12f7fd6ff` 和 `67f29caa9bab38a5d2f8c568d3133c9002a07f02`。差量为新增 172、修改 4、删除 0。完整过程及逐路径差异在 `INVENTORY_VERIFICATION.json`。

正文通过正式 GitHub connector 按固定 commit / blob 取得，保留每次工具原返回，逐件核 Git blob、长度和 SHA256。最终是 **67 件、1,495,061 字节**：其中 58 件属于本次变化，9 件是解释依赖／生产接口的未变正文；其余 **118 个变化路径没有取得正文**，不记为源码审查完成。首次 HCSN_PFT_AUDIT 文件请求返回 UNKNOWN，原错误保留，随后只读已知准确 blob 成功取得原字，没有据错误推定文件缺失。

阅读范围分别记录为：Python/Rust/Markdown 全文语义阅读；JSON 全量解析并核关键字段和每个保存记录；Core 全量解析且结合完整 generator 审阅；base64 内核／表格全字节解码和 SHA 验证但不加载。16 个 Python 正文只作 AST 解析。没有把目录清单、API 成功或正文哈希当作候选执行。`READ_LIST.json` 列出每件文件及阅读方式；`UNREAD_CHANGED_PATHS.json` 列出未取正文的 118 路径。

本审不声称：全部 176 正文／全仓／其他分支／其他仓库已审、最新实时 HEAD 等于此固定快照、CI 通过，或所有原 remote NPZ／GB 级权重被本次重新下载读回。引用研究文档内其他分支的结果时，明确视为作者保留的历史描述，没有在本次重做其独立原件审计。

## 2. Event stem 的实际能力与限制

### 2.1 执行的是完整 dense 多层模型，不是旧四维字段表

直接读取的 `upstream/model.py` 与 `config.py` 给出输入 `[batch, events, 32]`、每层 `drive/time/gate/out` 四个稠密矩阵、输入投影以及七个四维头。每层的 rate 由该层当前输入产生；该层之前的 ready/boundary 通过两状态 affine recurrence 续接。sequential 和 parallel scan 实现同一个指定实数递推，浮点顺序不同。时间步由 time gate 控制，不能拿固定 h=0.1 的另一 phase 内核替代。

`program.py` 用 CPU 解析 DCT 等公式产生 F32 系数。构造可实际生成大参数数组，也能按名字和区段恢复；它没有训练数据或 optimizer 步数。独立可编辑槽位、物理存储标量、解析构造的自由度、已获得语义知识应分开陈述。

| 档位 | 层数 / 宽度 | 实际参数标量 | 参数张量 / 线性站点 | 每条流的两状态标量 | 保存的物理 checkpoint 字节 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 24 / 1024 | 100,824,092 | 208 / 104 | 49,152 | 403,322,992 |
| 0.5B | 30 / 2048 | 503,687,196 | 256 / 128 | 122,880 | 2,014,812,272 |
| 1B | 38 / 2560 | 996,692,508 | 320 / 160 | 194,560 | 3,986,869,360 |

本审从全部保存参数记录的 shape/numel 重算总量，与 `4LD(D+1)+61D+28`、tensor 数和构造回执相符；逐线性站点保存 hook 次数均为 1。这证明该次有限前向的站点覆盖记录一致，不证明每个参数方向的可辨识性或所有输入上的功能。

### 2.2 三档实际资格是明确的有限数值结果

三份结果均为冻结 v1 qualifier，18/18 保存功能门通过。输入是固定合成 `[4,6,32]`；环境记录是 Python 3.14.4、NumPy 2.4.1、Torch `2.13.0+rocm7.14.0`，`device='cuda'` 实际设备名为 **AMD Radeon 890M Graphics**，不能写成 NVIDIA T4 或当前 CPU-28 环境。三档外层耗时分别约 10.6724、26.1070、52.5767 秒，未经缓存／顺序控制，不能据此宣布通用性能排名。

保存的 sequential/parallel 最大绝对差分别为 2.38419e-7、2.38419e-7、1.78814e-7；CPU/GPU 诊断最大差分别为 7.45058e-7、1.01328e-6、2.38419e-6。CPU/GPU 比较在 v1 的 `checks` 外，不能仅由顶层 passed 推出；本审分别核到三份诊断自身均通过。冷加载和 head 回滚的保存重放差为零，但从默认状态重放，不等于在途状态迁移。

当前 main 的 `qualify.py` 与 `qualification_helpers.py` 已进入记录 v2，三档原始 source pins 与当前正文只有这两处差异。数值主体、构造、head helper、协议和参考源仍同字。历史成功不能改记为新 qualifier 三档执行。v2 的现成集成结果只覆盖 smoke 成功和注入异常后的十组 raw 数组保留；相关失败记录实现的文件 fsync／原子替换也不能冒称生产 owner 的目录持久承诺。

三份原 raw NPZ 共 45,772,683 字节的 metadata 已与原 index 对齐，本次没有取这些 NPZ，也没有重哈希大权重。保存 JSON、源码相符和作者记录的原件资格构成证据；本报告不把它扩成独立逐张量数值回放。

### 2.3 当前 consumer 不能直接承担训练反向

`consumer.load_cpu()` 给所有参数关闭 `requires_grad`，`forward_checked()` 明确使用 `torch.inference_mode()`。`head_patch.py` 是 CPU 有限锚点投影／线性解，再把 F32 head 写入；它没有向 event 主体或四模态生成器传播 NDU cotangent。

七个头 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 目前是四维、无量纲的坐标 probe。角色名不提供文本 token、像素、波形、视频硬输出，也不提供校准概率、目标质量或全局 C0。旧研究中的任务失败、主体／head-only／persistence 对照不能被这些坐标资格覆盖。预算控制器文档也保留了新读出相对零动作仅 4 胜 / 12 负的事实；那是另一个数值控制组件的历史记录，不是当前多模态收益。

### 2.4 续接已解决本地同环境状态保存，不是生产 fencing

`session_state_v1.py` 绑定 model/consumer/head/encoder/preprocess/projection/generation/session/profile/cursor 与两完整 F32 状态；写入使用临时文件、file fsync、原子 link、清除临时名和目录 fsync。读取核完整 hash、dtype、shape、状态域和精确 metadata。

实际 v1.2 是三个独立 CPU 进程：baseline 七事件、prefix 三事件、resume 四事件；generation=7、head edit=None、同一输入和数值环境。十个输出比较在保存结果中逐字相等，十类错误身份均被拒绝，原快照 198,326 字节。这里检查了所有 JSON/source pin 及比较字段；没有独立重读三个输出 NPZ 和状态 NPZ。调用方提供的 expected binding 不是外部认证，也没有生产 writer epoch、revocation、删除 frontier、原子状态/策略提交或多进程争用结论。

## 3. HIA phase：真正原生、明确整数域、有限资格

### 3.1 原字、调用和精度

| 项目 | 当前固定证据 |
|---|---|
| Core | `hepta.hia.program.v9`，1 函数、3 块、313 条 ops；原 source SHA `4133b223…`，canonical Core `676c0d18…` |
| native | Linux x86-64 ELF shared，21,912 字节，SHA `1218de9c90d6e77f49bb8271bd7d6b370ef2e3038f46e2d748a73dbaacc4d3fa` |
| 表格 | 129×15×2 个 u64 little-endian，30,960 字节，SHA `ef4f7e4a9d3cd05b1b54a055e498e2afecfbb50ee337133f9a81098e8f3a9541` |
| 逻辑 ABI | `(readbuf table, mutbuf state, i64 drive, i64 target) -> u32`；foreign buffer cap 1 MiB |
| state | 8 个 signed Q24 i64：x、v、b、margin、Call、Risk、表方程 residual、iterations；64 字节，输入读取前三词 |
| 域 | x/v 在 ±32；drive 在 ±8；b/target 在固定两边界词内；host 还作 extent 守卫 |
| 求解 | 原生完成查表／插值、boundary relaxation、32 次二分、状态/输出回写 |
| h | profile 固定词 1677722/2^24；来源实数模型写 h=0.1，二者不是精确同一个实数 |
| host 工作 | 浮点有限值和域验证、Q24 转换、需要时的 logit→physical-target sigmoid、文件/表格加载与结果验收 |

表格由 host 的物理解析实现生成；不意味着每次 native 调用又执行 NumPy/SciPy。另一方面，rate 网络、dense matmul、事件 scan、完整 NDU C0、CE、系数 VJP 和硬 codec 没有由这个内核执行。保存 backend opcode 清单是整数、控制流、buffer/owner 操作，没有 F32/F64 transcendental/dense 运算；把浮点位模式装入 u64 也不会产生浮点语义。

原始 authoring 记录保留了两次 inline workload 过大被拒绝，第三次换为这个较小的**独立**表格 profile 后准入。不能将较小表格的资格泛化为先前大表或任意采样分辨率。`PHASE_MANIFEST_COMPLETE_READBACK.json` 已核此包原清单全部 18 件，不遗漏这两次失败。

### 3.2 实际原生证据及不可扩大部分

保存的 HIA build/evaluation 记录绑定相同 backend/catalog/context、Core、ELF 和原 workload。两用例分别为有效表返回 0、空表触发 abort（returncode −6）。baseline 和 candidate 是同一份 ELF，原 VM/native 完整 external-buffer hash 一致；outcome=`unchanged`，`adopted=false`、`runtime_slot_changed=false`、`net_optimization_benefit_proved=false`。这不是一次原生优化收益试验。

Core admission 的 proved 仅指已安装 verifier 接受准确 Core；encoding check 的 proved 是同一实现重新发射／链接得到相同字节。原件明确没有 independent Core-to-machine refinement、whole-language soundness、全部 native 资源上界或 FFI pointer liveness 证明。native 调用依赖有效独占 mutbuf、未并发改变的 readbuf、平台 loader/libc 及 host。不能把这些保留前提改成“全图安全已证”。

另有 7×256=1,792 条实际 native trajectory 保存词，以及单次禁止参考 fallback 的测试。对保存轨迹重新汇总得到最大状态差 x=0.000898232947795119、v=0.00029001421591468013、b=2.32736541372347e-7，与原汇总逐值相同；整数表方程 residual 最大 3 个 Q24 unit。这里的 physical state/residual 是已保存参考计算结果；本审没有重新算该参考，因此这是原件内部一致性，不是新物理误差认证，更不是全部合法状态的统一 IEEE 界。

## 4. 固定 main 的真实 Rust 接口

为避免只引用旧审计 prose，本次额外取回并全文审了六份固定 0b508 Rust 原件，共 98,503 字节，Git blob 与完整 main inventory 一致；这六文件在本次 main pair 中未变化。

| 真实入口 / 符号 | 可直接复用的合同 | 接 event/NDU 的具体缺口 |
|---|---|---|
| `CellInputEncoderV1::encode`, `CellEncodedInputV1` | observation 与现有 checkpoint、encoder digest；返回 Q24 特征和实际 consumed/truncated bytes | 当前 research F32/768 或 event latent 没有该生产 adapter，不能只换 digest |
| `NeuronRuntimeConfigV1`, `NeuronModelPort::execute` | 1..512 输入特征、固定 encoder/head/weights/device/quantization；真实执行 receipt、latency、resident bytes | 模型实际驱动、数值转换、校准与 final-use authorization 尚须相同 owner 栈准入 |
| `SharedEncoderOwnerV1::encode_for_cells` | 1..4096 Q24 输入/输出；一次 driver 调用后 Arc 共享，完整 input/feature digest | 宽度可装 event latent，但下游 512 门仍在；该 owner 不自动保存 event 两状态历史 |
| `SharedStemQ24BufferV1::borrow_for_head` | 原 immutable feature hash + 每次 scope/principal/generation/epoch/lease/revocation/head 检查 | 纯 buffer 不认证 access claim、不授执行权；projection digest 必须绑定完整压缩/量化规则 |
| `CellRepresentationV1` | 两个等长 drive/prediction，1..256 Q24 分量、范围 ±8 | 七个四维 probe 不是十一生产角色的任务输出；2560 hidden 不能直接放到此结构 |
| `CellStateOwnerV1` | dispatch 前 durable admission；pending/queue-cost；状态、策略与 admission 原子 commit；UNKNOWN 同 operation reconcile | research snapshot/ReturnStore 不等于该 owner，不可把可重放文件当 writer epoch/CAS/采用批准 |
| `CellDefinitionV2`, `CellCapabilityProfileV1` | 十一 role、各 observation/output/state/termination/objective/resource/evaluation digest，`DENY_ALL` | 角色声明不提供 evaluator、retrieval、planner 或塑性算法；需要真实能力实现与目标输出 |
| `verify_pft_parameter_shards_v1` | 2..16 logical owner；每 owner 恰一个≤64 MiB F32/F64 raw stream；layout/byte/lineage 绑定 | 最大 F32 268,435,456 标量。0.5B/1B 分别至少31/60个64MiB payload，超过该 V1 owner 上限；必须新版本布局/owner合同，不能拆成隐藏多片绕门 |

这些是可用的真实 API，不是 stub；本审没有编译它们，也没有证明 canonical startup 当前已选中研究 event stem。`CellDecisionReceiptV1` 的 representation 用 Arc 保持原始值，policy 仍是 ppm，latency/queue/resident/allocated/checkpoint 另有字段。研究 F64 C0 价值、概率和原位 fee 不应覆盖这些字段或被重命名成 Q24 证据。

## 5. 对当前 NDU 模态训练的具体接线差距

`INTEGRATION_MAP.json` 提供机器可读映射及验收条件。最小研究接线必须先选择研究目标，而非仅扩大模型：

1. **输入与同信息比较。** 保留现有公共 observed/encoder/Memory identity；若 event stem 是新辅助表示，为 768→32 或 S400→32 建立显式版本化 projection、时间次序与 missing 含义。禁止用目标标签或后释放目标生成 event 输入。相同 Direct/strong-static 需消费同一合法信息和相同可用输出集合，新增 encoding/状态/重算费用须入原价格合同。没有理由因这次主仓进展改写已冻结 CPU-28/N7。
2. **状态与多分支。** 每条 observation/owner/action 分支拥有自己的完整 `(boundary, ready)`，不能只存最终 hidden，也不能跨 P17/P37、不同 head generation 或 child 分支共享可变 state。声明 state layout、浮点原字身份、initial state、每个 fork/copy/restore 与 scope；若选择 Q24，需另作实际表示与误差合同。
3. **完整反向。** 当前 inference consumer 不能提供 gradient。新的研究训练 port 应返回实际 forward/tape；将 terminal/readout、action logits、law/coefficient、state continuation 的 cotangent 汇合一次后再经过 event recurrence 与 encoder port。已有 NDU `StatePullback.full_state` 含 ψ 项时，不得再把诊断 coefficient bar 加入一次。hard codec/argmax/离散 missing 的梯度边界仍明确。此前独立 NDU 反向或 scalar pure 资格不自动覆盖新 event 图。
4. **原生边界。** 现成 phase 内核最多可作为一个单独声明的三状态控制子算子。若目标是 event affine recurrence 原生化，应另定 coefficient / state / rounding / dt / signed-domain 合同，保留 host rate 网络；若目标是完整 dense event graph 原生化，还需要 matmul/非线性/scan 的实际数值实现及返回，不能用 phase 成功替代。对当前 F64 NDU C0/native scalar worker，应继续原 ABI 与风险负号/费位置，不能替成这个不同的 Q24 implicit phase。
5. **保全与实际采纳。** 参数 raw bytes、所有新 state/tape、request/return/exception、按角色实际调用与字节/CPU费用完整保留；跨进程及生产接线必须走现有 owner admission/commit/reconcile，成功 marker 单独不足。训练候选需独立新 source/actual、明确价值改进和强静态比较，才谈采用；不得借 matching digest 代替 authority。

最先可落地的工作是独立窄 **research event representation port**，而不是修改生产 dispatch：保留原 S400/模态输出与目标，声明新增 projection/state/tape，再用现有有界研究记录器保存它的实际调用。若先解决产品接口，则可单独实现纯 descriptor／字节 admission adapter，但其通过不能叫真实 model execution；实际 worker、typed 数值返回及 owner receipt 需分阶段闭合。两种优先级取决于需要改善的实际任务，本审没有替它们启动新试验或批准采用。

## 6. 明确保留的未覆盖项与失败记录

* 未取得正文的118个变化路径保留在独立清单；其他分支/仓库的出版、训练和语义评价只按来源描述，不替它们背书。
* 三档 GB checkpoint、三份 raw forward NPZ、session 输出/状态 NPZ未重新下载；不把现有 SHA 指针当本次实际内容全读。
* 所读 architecture 文档提到的另一“两状态 affine 独立 Q24 profile”未在本次固定 main 增量找到可绑定的对应实现/实际原件，本报告不据该一句提升 event stem 的原生范围。这里实证的是 x/v/b 三状态 profile。
* 当前 main 的六份 Rust 与原被审路径相同不等于完整生产链无其他缺口；本次没有 CI、运行时 live manifest 或远端健康检查。
* 本审最初只读检查脚本缺一个右括号，执行在 Python 解析阶段失败；原脚本和完整 stderr保留。`check_saved_evidence_v2.py` 仅增加该括号后运行，2,024项通过；差分独立保存。该问题没有触及候选或科学输出。
* HIA 原 authoring 两次准入失败、v1 qualifier 三项勘误、当前审计 fetch UNKNOWN 均原样保留，不把历史过程改写为首轮全部成功。

所有结论对应固定来源与明确范围。新的接口资格、模型训练、HIA 内核实现、GPU/CPU 实验或生产采用均没有在本审启动。
