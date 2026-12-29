# HIA 标量 floor actor 与 Rust Full400 的独立接线

## 本片闭合什么

本片将已经资格过的 `floor_actor(u8) -> u32` ELF 与实际 Rust 全400维状态执行器相连。Rust 运行原 encoder、ResetDeposit 初态、选中创新概率、带符号的 A/B driver、每段16次真实 QVI tick，以及一次 HCSNO002 paired head。Python 的部署职责只有固定字节准入、密封加载该 ELF、有限跨进程消息、原件保全及执行后的比较；不 import NumPy，不调用 Python 物理模型。

这是新的 `hepta.hcsn.qvi.floor400.v1.rust-carry.ipc-hia-u8-u32.innovation.cap40`。它不改变旧 cap38、Prepared400 cap39、Tree400 cap39 或已有 HIA/NumPy cap40 证据。HIA 仍只计算标量动作及预算 quote；没有把 F64 encoder、400维 carry、创新核、tanh 或 paired head 降低到 HIA。

固定模型为旧 synthetic selected candidate `d3067327…`，固定 floor table 为 `cab6665c…`，固定 ELF 为 `d9b37062…`。只使用原来的两个公开 synthetic observation 和原有限支持矩阵，不宣称 learned actor、新训练、泛化、未知语义状态最优、自然四模态或硬件加速。

## 原语与模型身份

原生基线是 `a8fc65a902e21f5ea7864321f83d09b89d6122c0`。新增模块复用现有 `BoundaryCursor::start_cursor_accounted / advance_accounted / finish_accounted`；旧三种物理运算和 `hcsn_qvi` 源码零修改。新账本复用其实际调用计数，不沿用 Tree400 的 cap39 价格或树谓词。

新 HCSNF001 固定1952B，绑定 HCSNO002 全字节摘要、原 NPZ 摘要、旧完整模型身份、旧 floor policy 身份、visible-kernel 身份和实际 ELF 身份。它保留原 driver、15×2创新权重、两bias、原未执行 actor 的48个参数及两个64维 observation。原 actor 参数仅参与原九块模型身份重算，绝不被本片作为 actor 执行。

Rust 从实际 HCSNO002 参数、HCSNF001 的原字、mean和创新源身份重算旧完整模型 SHA；只接受固定 selected model。两个 observation 的1024原始字节另有固定SHA，不允许调用方把任意新样本加入已知域。构建脚本只从保留 NPZ 读取原F64字节，不重新初始化、训练、encoder forward 或导出生成新数值。

## 所有权和 IPC

`Model.start(request)` 先检查模型/配置绑定，再唯一初始化完整状态。请求656B只含 observed64、模型与配置身份、source identity、两个u4 bucket、两个创新uniform和一个token uniform；没有目标、答案、未来状态或预选路线。

`Ready.issue()` 消耗 ready owner，先收 controller 的一个单位，再检查已知 observation 原字和内部状态。得到 `Pending` 后，ready owner 不再存在。pending 持有同一个400维 carry，无 Clone、可写状态入口或从外部状态重新构造的函数。

challenge 摘要绑定内部session身份、model/config、整个请求、当前 generation、实际剩余预算和实际400个F64字节。session身份由Linux OS随机进程namespace与私有原子递增counter构造，调用方不能指定；同内容的两次start也有不同实例身份，counter耗尽或OS随机源失败在初始化前拒绝。这个公开关联ID不采样策略、不携带凭据，也不是对恶意宿主的认证证明。Rust 通过 stdout 输出只读 challenge；固定 bridge 验证 framing，实际调用密封 ELF，保存原 input/return/耗时，再把80B response送回。response同时绑定 challenge、u8输入和已加载artifact。`Pending.accept(response)` 一次消费该pending；旧回复、相同内容但不同owner、跨模型、跨artifact和错误quote都不能推进状态。

有效quote不会直接扣掉18或3。Rust先分别进入实际操作、记录计数，再在该动作全部完成后核对quote中的剩余预算。A/B只执行选中创新和选中16 tick，没有全树展开。继续动作得到新的 ready owner；Emit消耗最后owner，唯一运行paired head并返回输出。跨进程失败不能恢复旧owner。

**证明边界：** 接口中的摘要和返回字不能凭自身证明 ELF 被调用。实际调用证据来自冻结bridge、密封artifact SHA、原始逐调用journal和与固定Rust binary的消息对应；HIA既有lowering证明仅针对其标量程序，不证明 Python、IPC、Rust F64 或操作系统。

## 新 admission 与旧 exact-key 的区别

实例身份范围限定为本协议通过exec启动的resident Rust进程。Rust子进程不在namespace初始化后fork；本片不证明任意外部宿主fork后继承OnceLock/counter的防重放性质。bridge还检查180请求中实际产生challenge的176个session各不相同；这是本固定矩阵的检查，不是跨任意进程的唯一性定理。

旧 HIA/NumPy deployment用整个 NumPy400原字构成 lookup key。Rust不同归约顺序和libm可能有ULP差异，因此本片不偷换旧key或声称与旧字节逐字同一。

新 profile 的准入域是：固定模型、固定两个 observation 原字，以及从唯一 Rust 初态经本profile选中转移派生的内部carry。每个实际carry仍用全部400原字产生新的 `hepta.rust-floor400.observable.v1` identity。外部不能导入 state；未知 observation在初始化后/controller已进入时拒绝，费用2、HIA调用0。执行后才将这些真实Rust数组与保留NumPy原件按预先固定的1e-10缩放误差比较；这个容差不参与在线admission或HIA决策。

常数floor策略本身不需要读取神经特征：非叶层14/16 Emit、1/16 A、1/16 B，叶层强制Emit。创新概率仍由当前真实readout8、encoded5与时钟2构成15维输入，经原15×2固定创新权重计算。没有把15特征硬塞进HIA的有限整数ABI。

## 费用、失败与原子提交

新cap40规定 init=1，controller/admission=1，选中创新=1，实际tick=1，paired head=2。两次最大refinement是 `1 + 2×(1+1+16) + (1+2) = 40`；完整停止路径分别是4、22、40。HIA看到的是controller前39、21、3。quote是完成后预期余额，不是第二份费用。

paired head在Rust中复用HCSNO002，包含42投影、token概率、32 missing-pixel sigmoid和u8读出；这个显式合同中的两单位不是硬件运算数、时延或PNG编码费用。没有运行PNG codec。保留old learned actor参数不产生actor调用。

每个已进入的操作收费一次，返回失败不退费。`advance_accounted`仍以整段提交状态；如果第3次真实tick之后发生事务失败，原state未提交，但那3次tick及前面的init/controller/innovation都已收费。成功调用数和提交ticks数分别保存。

结构化Rust错误保存last committed full400、实际attempted/completed计数、原返回字和已完成visits。bridge每次真实ELF调用前后都写入并fsync原始journal，Rust stdout保留原字。

操作系统终止或损坏IPC可能使某个调用是否完成不可知。此时不把缺失终态写成0执行；保存最后完整challenge、原始prefix和保守费用区间。第一个完整challenge前区间为[0,2]；已发challenge后，上界包括可能完成的当前动作以及可能已进入的下一controller，封顶40。只能报未知，不能重试或恢复这个owner。外层570s监督只终止本任务进程组，原失败目录不覆盖。

## 首次资格矩阵与比较

上述费用是本profile声明的科学操作计数。模型解析、进程启动、哈希、nonce I/O和IPC字节处理未另设硬件价格；其实际运行开销不能据这些整数推算，也不能用它比较吞吐或时延优势。

先运行新增9个 `floor400_` Rust测试，核对边界、实际spy计数、未知context、错误quote、跨owner、同字节不同session、陈旧回复、transport failure和tick rollback收费；这些单测是明确的未训练构造fixture，并非声称调用ELF。旧350/1024/Tree400矩阵不重跑。

随后只构建新release example，并保存实际binary SHA、完整被测source和依赖manifest。运行原172个正向有限trace（每context86），另8个明确负控。172正向trace应实际调用ELF348次、创新核176次、QVI ticks2816次，产生一次init和一次head/trace，费用3856。负控另增加4次真实ELF调用、16ticks和28费用；三个preflight、未知context、transport EOF及故意变异的交付回复不能被混记为ELF本身失败。

对原520个数组的146,424个primary F64坐标进行独立stdlib比较，缩放误差固定1e-10；动作、预算quote、调用数、route/sign、像素和token均按协议检查。创新uniform来自原保留矩阵的中点，分支阈值margin必须大于1e-6。每context全部path mass应归一，平均抽象费用209/32。不会重新运行旧NumPy物理模型，不计算新的target-law或NDU收益，也不把原CE值嫁接为新profile的测量。

所有输入、源、实际binary、原始stdout/stderr、每次response原字、失败prefix、比较结果和完整manifest保全。容差、次数、原模型、bucket或收费不能在失败后原地修改。

## 源分阶段和执行顺序

本片超过单一小改规模，交付按三个可审阶段：A wire/model/ledger+核心owner；B固定probe与实际ELF IPC；C9测试、机械prepare、保留证据比较、协议与冻结清单。全部阶段先由根代理完整审阅并Git发布，生成匹配本manifest的publication receipt，再开始任何首次tests、prepare或科学执行。旧v2复制旧freeze receipt的问题不重复：runner强制本source manifest、Git pin与实际binary gate收据三方相同。

现有Linux x86_64授权CPU路由即可执行；不申请新云资源、不查询缓存凭据或绕认证、不触动自然private任务。桥接仅需Python标准库，不依赖原NumPy版本；其实际Python、CPU affinity、binary/ELF、构建工具链和依赖仍须记录。原科学结果始终保留并单独标记。
