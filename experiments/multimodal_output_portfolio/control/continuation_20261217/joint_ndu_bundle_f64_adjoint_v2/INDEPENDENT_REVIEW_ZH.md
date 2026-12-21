# F32 前向 / F64 全参数伴随 v2：独立静态审阅

## 1. 结论和审阅对象

对作者最终包 d6ed97759db139105eb40ca96b2e255d02ca3218 的 17 个 payload、四份新源码全文（335、799、210、410 行，共 1,754 行）、未改的独立 JVP 246 行、三个完整差分及具体启动控制进行静态审阅后，未发现阻止 ROOT 发起本次固定功能菜单的源码、数学或合同问题。本结论不预填功能测试结果；旧 F32 作业的 13 项失败保持原样。

本次另完整核对 ROOT 的具体 INPUT 9528dd54ea10e7f5fbe47050c143f722967c63db、bootstrap 1211b68ee94b93ca05b14161b1670e251a29e83b 和实际 PROCESS 68e5aed4a02cdf080f2d5612197181d521acf846。具体 INPUT 只将 execution_binding_complete 设为 true、runtime.affinity 设为 [0]。反向还原这两个字段后，与作者模板的完整 JSON 对象相同。bootstrap 反向替换新目录、runner SHA、INPUT SHA 和 schema 后，与已保留的旧 bootstrap 逐字相同。

所有源码审阅、保存证据读取及元数据核对均未运行候选 Python、Torch、模型、VJP、JVP、codec、测试或 receiver；未调用 H、未写 Git ref。新远端 staging 的正常状态来自 ROOT 报告，不算本审阅者独立现场观测。正常 create/full-fetch 仅用于不可变文本保存。

## 2. 全 16 块 F64 伴随是真实反向图，不是用参考答案替代 VJP

primal32_adjoint64.py 为固定实际 F32 checkpoint 建立 16 个 F64 shadow leaf，共 827,123 个参数坐标。F32 参数、算子输入和前向结果保留为 chart 的固定原值；F64 leaf 用来指定该 chart 的连续一阶方向。quality 与 objective 两次建图均从同一参数点和保存的参考对象出发，没有偷偷改变 checkpoint 或原点。

线性算子的 backward 使用固定 F32 前向输入和权重的 F64 表示，形成 W0·dx、dW·x0 和 db 三条通道。tanh 的局部斜率使用其保存的原前向结果；原 head 中的 F32 innovation 次序以及 policy 中的额外项与原模型被审的 linear/initial/policy/head/advance 方法相符。这里验证的是明确声明的连续局部 lift，绝不是逐次 F32 舍入程序在实数轴上的普通导数。

bundle 的 native 路径仍调用 torch.autograd.grad，直接向上述全部 16 个 leaf 取反向结果。每块有 dtype、shape 和 finite 检查；allow_unused 返回的 None 被明确物化为同形零块，不能用独立 JVP 或有限差分数值填充。新 full-gradient dtype 为 F64，所以小的两个偏置坐标可以先在 F64 中相减；旧的两个 F32 词各自舍入造成的信息损失并未被倒推为“原 F32 实现已经通过”。

未改的 saved_forward_tangent.py 仍独立从保存的 forward、模型权重和固定方向推 JVP。它没有读取 native gradient 作为参考值。该参考使用自己的 math.tanh 计算 640 个斜率；新 native policy backward 的 640 个 Torch F64 tanh 斜率属于另一条计算路径。两条路径最终仍由原固定容差比较，不能把其数学同构当成数值逐字相等。

## 3. raw policy 归一化后的 Jacobian 等价条件

设保存的正 raw 权重为 p，S=Σp，r=p/S。原参考局部 softmax 形式为

Jp = diag(p) − p pᵀ，

而新稳定 native policy backward 使用

J* = diag(p) − p pᵀ/S。

当保存的 F32 p 的和并非精确 1 时，两者一般不相同。它们不能被称为“同一个未归一化 raw Jacobian”。本包中需要相同的是经过正规化 N(p)=p/S 后的映射。其导数为

DN(p) = I/S − p 1ᵀ/S²，且 DN(p)p=0。

因此

DN(p)Jp = DN(p)J* = diag(r) − r rᵀ。

原参考 dp=p⊙(dl−Σp·dl) 随后通过正规化导数构成 dqc；新 native 通过 J* 后进入相同 p/S 使用链。完整 bundle 中对概率有梯度的消费为正规化后的 qc 和 qh；原 p 的其他保存或诊断用途不产生额外未正规化目标。因此此处的连续一阶映射等价成立。未来若新增直接依赖未正规化 p 的目标，该等价证明不能自动沿用。

对 cotangent g，新反向稳定写法满足

(J*g)i = Σ(j≠i) [pi pj/S] (gi−gj)。

源码按 10 个无序对累积正负贡献，再乘各 policy logit 的 a_i=1.5[1−tanh(z_i)²]。对于 floor mixture c=11/16，正规化 softmax 的方向关系可写成

δ = c Σ(i<j) ri rj (si−sj)(a_i d_i−a_j d_j)。

这说明相消可以在成对 F64 差值中处理，并说明共有常数 cotangent 不影响概率方向。它没有证明有限精度下所有投影必满足本次容差；那正是实际固定功能菜单要回答的问题。尤其不允许把旧 13 项失败改成通过。

## 4. feedback、公共 alias 和全共享链

新 feedback bridge 的前向返回原保存的 F32 anchor，保留其实际字节（包括有符号零）；backward 承载 F64 identity 通道。文本的零反馈约定只作用于该反馈输入，不得解释成删除所有文本质量、状态或共享参数的导数。

bundle 先收集完整 cohort 的公开键，再构造 canonical shared state 和 qc 张量。同一个合法公开 alias 的物理出现复用同一张量；对应 cotangent 先对所有物理出现求和，再通过 raw weight、正规化和 actor 链。没有把跨 context 的 alias 悄悄拆成多份状态来规避约束。root/child 的原公开分区身份在 admission 中完整绑定。

完整 NDU 递归通道保留了 72 个 child raw weights 加 8 个 root weights。公共条件均值对组内值及外层 mass 的两条敏感性均存在。端点质量以原 Q32/payoff anchor 加局部质量差，费用在原 payoff 处计一次。context root 的梯度按原合同保存，未临时增加或删除平均因子。

actor-only 反向到 8 组 raw p 的独立检查，与全 16 块 native VJP 分开记录。固定展开中的状态前向不依赖策略概率的数值，因此 actor-only 是该固定图中的特定切面；它不是把真实状态反馈反向从 full VJP 中移除的理由。全链、分通道和 alias 检查继续分别存在。

## 5. 原固定菜单、失败保存和 16 容器逐字门

原 96 个 full VJP 保持为 48 quality、24 objective、16 channel、8 alias；另有原 24 actor VJP。48 个独立 saved JVP、3,792 个参考 matvec、640 个参考 tanh、216 个方向比较、960 个 actor 比较、24 个原值比较，以及完整 channel/alias 检查未减菜单。ABS=2^-32、REL=2^-10 保持原字。

新 policy_b 诊断保存每次 native 反向的五个 F64 词，并另保存可表示的 F32 导出词或明确的导出失败。F32 导出只用于观察精度损失，不反过来充当 native F64 计算。完整梯度的 hash 只能标识作者当时保存或遍历的数组，不等于第三方已重构全部 VJP；本包没有声称仅凭这些 hash 证明每个导数。

原正常字节 receiver 32722d460ce411e578d3f9c0005643994b941749 明确接收的是 COMPLETE_MENU_FUNCTIONAL_MISMATCH：原 exit 1，13 个 policy_b_e0_minus_e1 失败，其余菜单记录保持。原 manifest 1c943055d8fb5d80fa7f149295a777127c8656a9 与该 receiver 的 16 个 forward 容器身份逐项相容；每个 3,647,856 B，总 58,365,696 B。

新 runner 在写最终 RESULT 之前完整读取并 hash 新的 16 个容器，逐一比较原 manifest 和独立 receiver 提供的身份。该门是完整文件字节相等，不是只比较 shape、个别点值或头部字段。容器中的原 212 个 segment 保持原契约。尚未执行，所以不能提前声称该门已经通过。

SOURCE/INPUT 的最终后像核对仍在后续出版流程中；孤立看到 RESULT 文件并不足以接受成功。ROOT 应依原合同同时接收正常终态、完整 manifest、publication_complete 和所有必需产物。普通异常保存已经存在的失败前缀；硬杀、外部服务失联或 publication 未完成不能被合成为完整失败菜单，更不能合成为成功。

## 6. 具体部署控制、资源及实际预算边界

原作者输入集合为 105 个不同的固定源/数据文件，总 19,484,358 B，含 11 个源码文件 237,678 B、72 个 train 文件和 8 个 ZIP。8 个 ZIP 合计 8,829,309 B，因此原 8 MiB Colab private-input profile 不适合承载这一整套功能输入；这不构成云端一般不可用结论。

科学工作上限 180 CPU 秒/240 wall 秒，出版上限 188 CPU 秒/250 wall 秒，源码 RLIMIT_CPU 为 189/190，外层 260 wall 秒，1 GiB、swap 0、单 CPU、nice 15 均未放宽。完整 cgroup CPU 计费不从中扣除启动或子进程成本。96 次 F64 全梯度遍历计 635,230,464 B 的实际词宽工作，新容器比较另读取 58,365,696 B，已经在预算说明中显式列出。旧作业时长不证明本次一定够时；本审阅也没有性能测试。实际超限必须保留为超限。

具体 INPUT 的 SHA 为 fd76bd674fcf73f63748c61d604a45142d255f52c126db52d08bab7d320e9436；反向还原两字段后完整 JSON 与模板相同。ROOT 报告的 placement 与 staging 只是部署证据来源，本审阅没有再次查询远端。

bootstrap 用 /usr/bin/python3 -I -B 执行纯启动代码，先核 runner 和 INPUT 的完整 SHA、禁止覆盖已有 actual_one，读取自身 /proc/self/cgroup，并确认其自身服务名称。它仅对该新服务调用一次正常 systemctl --user set-property --runtime ... MemorySwapMax=0，将 swap 收紧为 0；不手写 cgroup、不更改历史作业。其后绑定本 PID 到 CPU 0，并核实际 memory.max=1,073,741,824、memory.swap.max=0、cpu.max=100000 100000、affinity={0}、nice=15。

这个 systemctl 子进程发生在科学入口之前，最多等待 15 秒；失败或超时阻止 exec。其 CPU 仍属于同一 cgroup。bootstrap 没有放松源码的 RLIMIT/ITIMER，也没有覆写 HOME、home 或 CODEX_HOME。核验通过后只 exec 一次原已固定的 Torch 虚拟环境解释器、原 runner 路径及具体 INPUT SHA。PROCESS 中嵌入的 bootstrap 与独立 blob 全字相同；环境变量、物理内存、CPU 配额、nice 和外层 260 秒均与原模板对应。

这些是对代码和请求的静态结论。实际内核配置、任务终态和输入后像必须由 ROOT 接收实际原件；T 不以本报告冒充现场资源或结果证明。具体 PROCESS 中“peer pending”保留其编制时历史，本独立包在之后给出结论，不循环改写作者/ROOT 原控制对象。

## 7. 元数据核对、限制和交付

三个差分均完整正反重建相同：bundle 14 hunks、56 加/32 删；functional 5 hunks、13 加/2 删；runner 9 hunks、62 加/6 删。作者 17 个 payload 全部独立正常全文取回并按 bytes/SHA256/Git 比较。原批 1,762 项只读元数据检查后，具体 INPUT/bootstrap/PROCESS 又完成 30 项独立文本与 JSON 谓词检查，共 1,792 项；这些不是模型或数值功能测试。

本审阅不新增候选、不变更任何 κ、profile、初始点、保护块、原 θ0 半径或实际质量筛选。它没有声称 F32 硬程序可微、当前 θF 存在、共享 θ 已全局最优，也没有声称全 F64 伴随一定修复了 13 项实际失败。当前允许继续的是 ROOT 独占的一次固定功能验证；新正常/失败终态均应按原门完整接收，并与旧失败并列保存。
