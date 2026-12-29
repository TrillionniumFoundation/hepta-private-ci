# 有限 NDU actor：六个 HIA 原生核的实际组合与独立读回

## 本次完成的结果

已将此前真实拟合的同一份有限 actor 权重接入 HIA 的正式资格、采用及公开 retained-call 路径。五个 logit 核与一个动作比较核分别完成正式链路，然后在一个实际进程内完成 **6 次 acquire、42 次目标 native invoke、6 次 release**。三份原始可见观测的选择为 **Prepare、L、R**，与冻结 actor 一致。

原生组合任务 1a2c1956f75-49c7-1529a 成功退出，完整 durable stdout 为 100 字节、stderr 为空，实际总墙钟 12.62889765901491 秒。独立保存读回任务 1a2c19f9cce-49c7-1548a 也成功退出，实际总墙钟 0.680716069880873 秒。读回器没有执行新的 HIA、模型、拟合或科学调用。

原生执行和保存复核解决的是这个有限 actor 的实际运行链。下一阶段仍需将完整多模态模型、未见观测和真实执行费用接到相应训练／推理目标。

## 连接的模型与接口

输入权重为真实 fitter 的 WEIGHTS.json，715 字节，SHA256：

6ee08f4a0fc22194f4640b2a2d101eefc39e0a8d869d6cbaed445bd14f27f884

该 actor 使用三个已保存观测、五个动作、3×5 个整数系数。分数的共同正分母为 $2^{97}$；比较时保留完整整数分子，不截断系数。对动作 $a$，形式为

$$
\ell_a(o)=\frac{b_a+r(o)w_a+s(o)v_a}{2^{97}}.
$$

$r$ 表示是否尚未支付入口费用，$s$ 是已观察事件的符号编码。观察接口读取真实正文中的 paid flag、已观察历史和合法动作集合；没有将观测 SHA 直接映射为动作，也没有读取未来事件。

| 已保存观测 | head 输入 | 合法动作 | 实际选择 |
|---|---|---|---|
| 尚未付费的根 | root=1，event=0，mask=7 | Stop、Quick、Prepare | Prepare |
| 已观察负事件 | root=0，event=1，mask=25 | Stop、L、R | L |
| 已观察正事件 | root=0，event=2，mask=25 | Stop、L、R | R |

每个 head 在 HIA 内完成两项可变特征乘法与完整的双字加减，分别通过两个调用返回 signed-128 分数的低／高 u64。比较核根据合法动作掩码比较完整分数，严格变大才替换，平局保留较早动作。每观测执行 10 次 head 返回与 4 次比较，共 14 次；三观测合计 42 次。

宿主只转接原生返回的字与动作索引，推理路径中的宿主点积和宿主分数比较均为零。实际实现由六个原生核和宿主连接代码组成；两次 component 调用各自计算对应 head，尚未融合为单个原生 actor。

## 正式资格、采用与生命周期

五个 head 各有 55 个 Core op，比较核 42 个；均落在已选择的单函数、单块、无外部副作用、最多六个 unsigned 参数与 64-op profile 内。六核分别具有自己的 context、Core proof、object、ELF、native proof、evaluation 和 adoption 原件。采用记录的 generation/epoch 从 0/0 变为 1/1，future_calls_only 为 true。

实际组合先通过公开 artifact-store 路径完整读取这些 backing artifacts，核对同一 context、候选、资格与采用，再获取六个新的 lease。一个进程复用这些 lease，最后逆序释放；没有直接查询或修改 worker 的 SQLite 状态，也没有用旧 lease 代表新的授权。

资格矩阵共 74 个 case，保存了 148 个 VM 返回和 148 个 native 返回。它包含三份观测的完整输出与非法参数、合法性、平局、signed-128 边界。各核 evaluation 使用同一个新 ELF 做 baseline/candidate 自比较，其结论为 unchanged。它提供该资格路径的相容性证据。

native proof 的适用范围继续遵循原报告：精确 canonical Core、object 与最终 ELF；已建模的 unsigned scalar 指令、返回／中止／内存及 ABI 条件；正确调用约定、活跃栈、加载与无敌对 interposition；所用 ISA 模型与 Z3 的可信假设。全语言、全部硬件行为、时序与侧信道性质仍需独立论证。

## 独立保存复核与完整回读

独立 reader 对完整 producer normal、全部归档成员、源前后、资格与采用、lease 生命周期、调用参数与原返回、journal 和 durable ACK 进行了核对。它在 1,124 次检查回调中完成：

| 关系 | 实际核对数量 |
|---|---:|
| 原生运行归档成员 | 298 |
| 正式 acquire / release | 6 / 6 |
| 目标原生 invoke | 42 |
| 完整 head 返回 u64 | 30 |
| 对应完整 signed-128 logit | 15 |
| 动作比较边 | 12 |
| 已保存资格 case | 74 |
| 已保存 VM / native 返回 | 148 / 148 |

大整数均从原工具文本解析，不使用可能已舍入的 JavaScript 数值投影。根端另行取回完整 archive，固定每个分片的同一文件 version，核对分片 SHA、连续 offset 和 EOF，再核整包 SHA，以及每个成员的 SHA、CRC、大小和完整集合。

| 完整文件 | 字节数 | SHA256 |
|---|---:|---|
| LIVE_ACTUAL.original.zip | 2,393,985 | 316f6c5c974f8967a8bad29498fded35693fc8ed1e52e0ce5c054ddd4607dd32 |
| SAVED_READER.original.zip | 38,136 | 5757a5b74b6ea48abb113310dc585ee149ceb449a55f5eee12d19b33fe768110 |

第一包 298 个成员展开为 10,301,803 字节；第二包 14 个成员展开为 99,018 字节。两包均已完整本地回读，源 before/after 原字相等。根端核对过程没有新增模型或原生调用。

## 与研究目标的关系

这一阶段给出了 HIA 在 NDU 输出组合推理中的具体实现位置：将已经获得的策略参数转为有明确 ABI 与生命周期的原生打分和合法动作选择核。NDU 的数学目标、观测中应保留的信息、共享参数策略的可达性、训练更新与真实输出质量，需要各自的证明和实验；HIA 执行链承担其中的数值执行与接口一致性部分。

这里延续此前有限 actor 的训练产物，实际组合时新增拟合次数为零。三个输入是固定原字观测，图外现金／预算状态、未见事件和自然多模态输入的泛化尚待实验。此前有限图的规范费用保持原样；编译、FFI、资格、保全和服务内部 helper 成本尚未完整并入费用目标。42 是目标 Q97 原生调用数，服务内部 helper 的实际总数仍为 unknown。

当前墙钟记录来自一次完整运行，尚无同语义负载的性能对照。源与结果均保留 performance_speedup_proved=false、external_model_or_discovery_costs_complete=false、global_language_refinement_proved=false。后续工作是融合核、增加真实观测范围、完成费用测量，并与完整 NDU 策略和多模态生成端点接合。

## 文件与复现范围

HIA_SIX_KERNEL_SOURCE.zip 保存六核、真实拟合来源与正式请求构造器；HIA_COMPOSITION_SOURCE.zip 保存实际公开生命周期外层和独立 reader。源包中的 source-only 状态属于冻结时历史，实际执行状态以本目录的结果、原始 normal 和两份完整归档为准。

SOURCE_AND_NORMAL_ORIGINALS.zip 保存本轮原始安装、绑定、派发、终态、日志、输入与根端核查源文件；ROOT_FULL_EVIDENCE_ADMISSION.json 记录最后整包回读结果。MANIFEST.json 逐件给出本目录交付文件的大小、SHA256 与 Git blob SHA。重新执行原生调用须使用新的明确运行身份并重新核对当前服务、slot 和 lease；保存读回则只需要本交付的既有字节。

