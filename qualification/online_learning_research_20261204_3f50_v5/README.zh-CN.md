# 去中心化在线 Cell 学习：第五轮研究与候选闭合记录

本快照在前一份原生证据提交之上，保存真实源码推导、可重复的精确小算例、独立审查和狭窄候选补丁。它不是终结报告；全部 blocker 尚未闭合，没有宣称已经完成 20 小时，没有启动定时续研或长时空转实验。所有候选仍各自保留准确执行状态，不能用静态审查代替编译测试。

## 1. 已经收敛的系统判断

用户使用其他 AI agent 时，可以在明确启用后，从实际请求和可见完成输出构造有来源绑定的样本，再用当前小 Cell 的局部读出参数在线学习。对固定特征与二次目标，直接求解权重本来就可以不用 BP。要把这条路线扩展到有用的去中心化学习，还必须分别解决：真实轨迹输入与标签、授权及撤回、可表达的特征、训练/保持样本、与当前父模型绑定的候选、独立泛化增益、实际采用、抗复制和唯一结算。一个 checkpoint、一次正确前向或较低训练损失，都不能独自证明上述全部事实。

当前实现与推导支持的是**有界、来源绑定的局部训练与验证路线**。用户数增加、并发 Cell 数增加并不自动导致表示能力增加、稳定组网或 teacher-independent foundation model。读取同一来源的高度相关样本不会得到同样比例的独立信息；没有路由与模块对齐，参数平均甚至可破坏两个行为完全相同的模型。[通信与增长报告](circuit/CIRCUIT_COMMUNICATION_ALIGNMENT_AND_GROWTH.zh-CN.md)给出精确反例、边界和真实代码依据。

## 2. 实际 Circuit 与最新分布式 MoE 的边界

固定 Hepta 原始 Circuit 路径与外部作者实现被分开审查。外部 DiLoCoMoE 的 16 份源/结果文件逐 blob 核实，固定提交 `7b397c94ac5b10ab21430bee39bb1af5c4a0af7b`；它的 inner loop 使用 backward/AdamW，outer 使用 SGD/Nesterov，同初始化的 worker 在单 GPU 上顺序模拟。随机数据流来自同一 train.bin，不能据此声称已验证异构用户的非 IID WAN 训练。

其通信数字是参数个数与同步周期的估算发送量，未包括接收、协议、授权或 checkpoint；专长指标是 tokenizer token 分桶与 top-1 expert 的互信息，不能直接当作任务级组织形成。README 路径、flat result 文件、计时区间和缺失原始 checkpoint 的限制均保留。官方 Decoupled DiLoCo 的资源模拟图与实际网络实验另行区分，不把所有来源混成一个实测证明。

本轮精确 Fraction 小算例证明了两个具体失败条件：交换 expert 顺序后直接平均可把相同的绝对值函数平均成零；简单尺度 gauge 的参数平均也不保持原函数。跨异构 Cell 需要兼容接口与数据上验证的功能对齐，不能仅靠编号或张量形状。

对当前 64 维特征、2 动作的示例，理想三角 FP64 统计量为 18,200 bytes，逐样本特征与目标为 528 bytes；统计量从 35 行开始才更小。当前 adapter 最多 31 条训练样本，因此不能将“上传统计量”宣称为现有小批路径的通信优化，实际完整 i128 数组还更大。另一个明确假设的延迟算例比较逐 Cell RPC 与节点内组合，仅用于说明网络临界路径，不冒充网络 benchmark。

可实施组织路线是：节点内组合小算子；跨节点以较大模块/批次为单位；保持 profile、父模型与输入语义；以单独的真实未见任务评估建立边权；对复制、相关性、延迟和资源占用施加成本；达到稳定增益后再做蒸馏、共享表示或新模型合并。结构变化也必须通过保持门。HIA 能表达/约束/降低局部程序时有价值，但它本身不提供缺失的表示、梯度或全局信用分配。

## 3. 不用 BP 的真实成本

[数值成本报告](numerics/NUMERICAL_COMPLEXITY_REVIEW.zh-CN.md)沿固定 Neuron `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc` 审查真实 fitter、solver、retention、artifact 与证书。原实现已经为多个输出共享一个 Gram 与一次 Cholesky，不能把重复 factorization 当作可消除的已有浪费。当前完整逆/condition 与 residual 诊断仍有立方成本；教师执行、特征生成、授权、持久化和冷读回也不能从端到端比较中消失。

当前 frozen adapter 训练+保持总行数最多 32，且两组非空，因此训练最多 31；实际 64D 下的参数 budget 限制动作数最多 15。底层 fitter 的 256 行、16 动作测试边界是另一层合同，不能混写。

本轮形成了一个**仅 ActionOnlyOneHot** 的真实优化候选：保持每个下三角元素的样本求和顺序，再镜像；跳过严格 one-hot 目标的零 RHS 贡献。其余 objective、prior、solver、condition/residual、Q24 冻结、artifact、保持条件与原保守 budget 不变。对当前两个示例，减少的只是原 dot-term 预算中的约 8.95%/10.55%；没有实测 wall-time 提升，不是 9–10 倍加速。

两个新增回归定义用独立解析有理数构造期待值，覆盖最大 fitter profile、零/tick/最大 Q24 输入、非零 prior、完整冷态模型、冻结通道和 exact budget。作者、root、独立 Cell 审查已完成；**尚未运行 rustfmt、编译或这些测试**。补丁、manifest 和审查在 `onehot/`。不得把任意 weighted retention 的乘法顺序套入此变换。

Dual solve 是下一条具体研究方向：当前 n 小于 p，但 FP64 分解、condition/residual 合同与最后 Q24 接受域会改变，必须定义新数值 profile 并验证真实候选，不能改算法后继续贴旧 profile 标签。已有整数目标差证书可作为部件，尚不能替代原完整 inverse diagnostic。

[DUST 审查](dust/DUST_REVIEW.zh-CN.md)核实了作者代码的 forward-only 实现，同时保留种群、重复前向、通信、采样、后处理和未计时区间。公开实现每 chunk 重跑完整 forward，不能借论文优化的后缀实现归零成本；1B checkpoint 梯度诊断也不是 1B 模型训练。论文相对另一种零阶方法的速度比不能转换成相对 BP 的优势。此前快照中的 WeightCode、WSP、SkillVec、CoreTab 分析继续由父提交保留。本轮没有下载权重或复制大型训练来填时长。

## 4. 实际在线训练接线的 A/B 候选

`training/` 保留冻结 A/B manifest、完整补丁、自然分阶段计划及 root/sole-runner 接口审查。A 在真实训练 journal 中添加只读 preview 与重新验证的 admission 域，保持 legacy wire/use_digest/permit 不变。B 从真实 presend 输入与当前 Replay 句柄构造有界训练/保持集，使用实际父模型和固定特征，校验外部 AuthorityLease 的 operation/destination/use_digest，并让异步读取与 blocking journal worker 共持有有限并发 permit。

并发容量限定 1–4，没有无界队列。取消不能提前释放仍在工作的 slot；已 admission 后的 handle drop 也不能假装工作从未发生。原测试的两个真实 mock-provider 请求用于检查接线与冻结通道，不能称作大模型能力转移实验。训练只产候选，未自动采用、发奖或创建授权 owner。

这些候选的源码来源边界已补齐：113391 的全部 165 个 Neuron blobs、8 棵内部树、1,642,155 bytes 重建得到原 tree；另有 69 个依赖/控制支持输入、944,645 bytes 的明确清单。其余 workspace 目录若用于衍生组合必须分别说明版本，不能借现有 194-root 图覆盖另一份源。**源码恢复不构成原 Neuron/A/B 原生门通过**；唯一 runner 尚须对准确组合执行原始顺序及真实 crash 父入口。

当前 ByteClass64 仍存在已证明的 AB/BA、同类字符信息丢失。新 order-aware profile 正沿真实 caller 和 retention consumer 设计，尚未纳入此冻结 A/B。不能靠权重编辑恢复编码已永久丢失的输入区别，也不能只放宽 digest 校验就宣称有序训练已接通。

## 5. 实际发现并修补的 authority CAS 缺陷

固定 `494689d10dde0883f9140b9ed6c42f1c97833fac` 的 `put_lease` 在 exact payload retry 时提前成功，没有验证 expected revision 是否为原 predecessor；非相同 payload 的 `saturating_add` 在 u64::MAX 边界可允许同 revision 替换。revoke retry 的相同饱和比较也会接受错误 predecessor，并影响回执中的前序 revision。

`authority-cas/` 候选用 `checked_add(1)` 要求精确 predecessor，然后才允许 exact retry；保持合法 MAX−1→MAX 及其原 retry。三个真实 durable-owner 回归定义覆盖创建/替换/reopen、最大 revision 的非相同替换、revocation retry。极高 revision 用明确的内部一致 fixture 设置，未声称执行了 2^64 次状态变更。

root 与独立审查完成，零 fuzz/offset 的原补丁重建通过。候选仍是 **SOURCE_ONLY_NOT_FORMATTED_NOT_COMPILED_NOT_RUN**。这是具体 CAS 正确性修补，不是未经证据声称攻击者已取得未经授权的 grant。未修改 issuer/API/allowlist，没有创建生产授权。

生产 ModelUpdate issuer 与 adopter 仍须落到真实授权 owner：已读原 offline signer 仅签其既有 H7 envelope/grant 类型，CALLERS 中 lease put/revoke 没有 product callers；这不能凭空升级为“已有生产 ModelUpdate 授权”。B 的最后授权读与后续撤回之间也不是跨系统原子事务，新采用必须重新验证。

## 6. PoUW 不能把计算、增益、使用与付款合为一个事实

[PoUW 证据报告](pouw/POUW_OUTCOME_REVIEW_V2.zh-CN.md)将 checkpoint 前向正确性、优化历史、数据取得历史、真实未来增益和最终采用分别界定。两篇最新来源只成功取得官方摘要，全文获取失败的边界原样保留，没有发明完整方法/代码或复现结果。另一份实际全文说明的额外 Merkle/Adam 通信与受限攻击模型，也没有被转换成通用证明。

抽样验证的漏检界必须明确作弊分布、条件采样与检测能力；未见任务上的 bounded metric 与样本单位必须在评价合同里定义。相同父模型/窗口的复制与重复 claim，应由实际唯一键和真实接受条件判断，不能用自造 JSON verifier 取代 Chain。[固定 Chain 调用链审查](chain-callers/UTILITY_CALLCHAIN.zh-CN.md)已区分三个实际 owner：原 Circuit 的 NoGain 服务付款、整数模型族的正增益 release/一次 claim、本地 adoption/PFT 数值执行。已有 parent/round/完整结果模型的 normalized 去重不依赖 author 或等价因子基；评分实际加载完整父/候选/control，release 前重算，claim 叶子绑定 sender。其任务收益域仍是明确的有限整数模型任务，不能直接改名接受 HMCELL3/Q24。

实际本地 adoption 也已经有 SQLite 选择日志、当前 selected manifest guard 与 PFT 数值预测，不是单纯 metadata。但所读真实入口之间没有由 funded paid observation 自动驱动这些本地采用入口的桥；当前权限和 FinalUse 必须由真实调用者继续持有。报告将缺口限定为实际 family、输入、owner 与消费接线，没有把原合同允许的 NoGain 服务费误报成学习奖励绕过，也没有建议新增一份无人消费的奖励证明来掩盖缺口。

## 7. 本快照后仍需推进的 blocker

| 范围 | 当前证据 | 剩余具体工作 |
| --- | --- | --- |
| 原生 worker | 实际编译超时；后态仅 lock 依赖排序，完整解析无依赖变化 | 冻结准确输入，按真实剩余编译成本决定新资格；旧失败保留 |
| A/B 接线 | 冻结 source、来源/并发/授权接口审查 | 准确依赖闭包、原 fmt/test/真实父入口/fix/finalfmt |
| CAS、onehot | 完整窄补丁与独立静态审查 | 在准确候选源上原包门验证，不能借旧通过数 |
| 表示 | 已有精确不可区分反例 | 新 profile 贯通采集、父模型、训练与保持消费，保留兼容域 |
| 组网 | 真实源码与对齐/延迟/通信推导 | 真实任务、模块对齐、路由稳定性和资源计量下的采用增益 |
| PoUW | 原 Chain 选定入口通过、PQ HOLD | 完整当前源资格、真实采用/唯一结算与威胁假设 |
| HIA | 原 operation UNKNOWN | 只能恢复原结果身份；不能换 key 借新实验覆盖未知 |
| 新 foundation model | 尚无相应训练与独立能力证据 | 共享表示、迁移/泛化、扩展曲线、教师独立运行及全成本实验 |

快照的 `CONTENTS.json` 记录每份本次保留文件的实际字节和 SHA。源码补丁与审查是可复核的下一步输入；相关假设、未运行项和失败都留在同一证据链内。
