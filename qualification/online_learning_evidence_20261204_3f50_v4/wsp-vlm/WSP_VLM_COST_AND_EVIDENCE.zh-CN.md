# 权重直接编程：目标权重无 BP，不等于无学习成本

状态：源码与论文静态审阅；没有导入或执行作者代码，没有下载模型权重，没有复现实验。日期：2026-12-04。本文用于 Hepta 的训练方案与 useful-work 验证设计，不把研究 harness 当作已经面向不可信矿工的生产协议。

## 1. 本次实际审阅对象

官方论文为 [Edits Without Abilities, arXiv:2611.39858v1](https://arxiv.org/abs/2611.39858v1)，提交于 2026-11-29。作者仓库固定在 `misraj-ai/wsp-vlm@0f800bf2bb292cef4040d00bb440da5da5e86e21`，根树 `ce848b23d29cb4524ccb0e937836952c3a102292`，提交时间 2026-12-01。这个提交晚于论文；未证明它就是论文实际运行版本。

完整树元数据有 91 个条目、76 个 blob。只取回并逐一核对本次需要的 11 份源码，共 101,393 字节；不是全仓语义审计。完整 SHA256、Git blob 和路径列在 `SOURCE_IDENTITIES_V2.json`。11 份源码均已分段阅读全文：policy、forward、agents、kernel、sandbox、bundle、driver、kernel_boot、edits、evaluation、scripts/eval/evaluate。第三方全文源码仅作内部审阅缓存，发布交付只包含本报告与身份清单。

论文报告 12 次编辑尝试，部分 OCR 指标改善，但某些数学任务的私有评测退化。其观察支持“局部行为可修复，但代理指标与真实泛化必须分开验证”，并非所有权重编程都不能获得新能力的数学证明。论文结果是作者报告，不是本次重新测量。[官方全文](https://arxiv.org/html/2611.39858v1)

## 2. 源码实际保证了什么

### 2.1 目标模型的梯度限制与编辑搜索是两层成本

`policy.py` 明确把静态规则定位为协作协议检查；`kernel_boot.py` 阻止常见 autograd/optimizer 入口。这些措施对配合协议的实验有用，不能单独证明任意 Python 程序在语义上完全不计算导数。闭式求解也不等于不学习：样本、标签和网络读数仍能进入参数构造。

`driver.py` 的真实工作流是提出程序、运行 Python、请求前向读数、收到反馈，再修改程序。它记录回合、工具运行、返回值和部分成本。因而“目标模型没有 backward”不能删去外部编辑 agent 的推理、搜索和试错成本。外部 agent 与基础模型先前训练的成本也不能被改写为零，但对于在线增量决策，应与双方共同依赖的沉没成本分别列账。

[policy.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/policy.py) · [kernel_boot.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/kernel_boot.py) · [driver.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/driver.py)

### 2.2 一次 forward 不是固定数量的计算

`ForwardServer` 的一次成功请求可包含多个样本，也可分别运行原模型与编辑模型。teacher-forced 路径先调用实际模型，再检查累计 token 和 activation 大小；因此被拒绝的请求可能已经花掉计算。失败不扣成功 pass 数，但有单独的失败次数上限；不能说失败可以无限执行，也不能在总成本中把它删掉。

该路径保存失败耗时。Hepta 若采用类似预算，资源账应包含所有已尝试请求、真实 token/样本量、缓存状态、I/O 和失败原因，不能只统计成功 pass。若模型调用本身可能突破预算，还需在执行边界施加硬限额，而非事后计数。

[forward.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/forward.py) · [driver.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/driver.py)

### 2.3 API 重试也不属于免费工作

`agents.py` 对不同后端实现了有上限的重试和等待；成功结果记录 attempts，部分后端保留 usage。外层回合耗时包含等待，成功返回的 usage 则不自动等于全部失败请求的供应商账单。审计时应区分已测耗时、已知 token、未知计费；不得用“最后一次成功调用的 tokens”冒充全部搜索成本。

[agents.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/agents.py)

### 2.4 有真实基底检查，覆盖范围也必须说清

`edits.py` 将编辑张量存为 float32，实际应用前转为模型 dtype。保存时以转换后的值计算更改与 SHA。`load_submission` 会将每个被编辑张量的原基底 SHA 与新加载模型相应张量比较，同时检查目标名称、冻结项、形状、有限值和编辑 SHA。这是实质性检查，不能声称它完全没有绑定基底。

但它逐项绑定的是被编辑张量；不能由此推导整个未编辑模型、tokenizer、路由和推理配置已经共同绑定。另一个可见差异是 `load_submission` 本身没有重新读取 `refuse_rescale`、`allow_vision`、`allow_connector` 三项条件，而在线 `EditStore.validate/check_name` 会使用它们。若借用它建立对抗性提交协议，应统一最终执行的条件检查；这里没有证据表明论文实验利用了这种差异。

[edits.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/edits.py)

### 2.5 实验身份记录不能直接当作链上证明

`bundle.py` 对代码的摘要截取为 16 个十六进制字符，纳入文件 basename；私有评估入口对代码摘要不一致给出警告。`scripts/eval/evaluate.py` 的数据摘要覆盖排序后的 id/reference，不能代表图片正文字节已承诺。它还以 `PRIVATE` 文件标识评测数据位置；这是本地流程约束，不是密码学隔离证明。

研究复现记录与 PoUW 对抗性证明承担的责任不同。Hepta 要绑定的是完整模型/编码器/数据正文/工具结果/评测程序/配置/成本约束的规范化身份，并在不一致时拒绝；不能把一个日志字段的存在等同于这些性质都已成立。

[bundle.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/bundle.py) · [evaluate.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/scripts/eval/evaluate.py)

### 2.6 校验数据的用途要按信息流确定

forward 工具会返回可见集合的逐项 reference 和得分。无论集合叫 dev 还是 holdout，只要结果不断反馈给编辑 agent，它就是自适应开发信息。真正的最终测试应在候选、预算、目标和验收准则冻结后使用；不能用命名替代信息隔离。`Run.blind_check` 另有 reserve 路径，私有评测入口也另行加载数据；不能把可见 holdout 与所有测试数据混为一谈。

默认驱动可要求耗尽成功 pass 或失败额度才接受结束。这是该研究流程的一种选择，不适合直接作为 Hepta 在线训练的资源策略。预算应是上限；当下一步实验没有明确待解问题或预期收益时，不能为了耗满时长继续占用机器。

[forward.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/forward.py) · [driver.py](https://github.com/misraj-ai/wsp-vlm/blob/0f800bf2bb292cef4040d00bb440da5da5e86e21/wsp/driver.py)

## 3. Hepta 应比较的总成本

以下是本次推导的记账口径，不是论文测得的加速比。对同一份已冻结任务与质量门，分别测量：

\[
T_{\mathrm{edit}}=T_{\mathrm{capture}}+T_{\mathrm{feature}}+
T_{\mathrm{agent}}+T_{\mathrm{search}}+T_{\mathrm{solve}}+
T_{\mathrm{verify}}+T_{\mathrm{durable}}+T_{\mathrm{adopt}}+T_{\mathrm{comm}}.
\]

这里的 search 包含失败候选和 forward；solve 包含矩阵分解、统计量更新或隐含 target-vector 优化。BP 基线也应包含同样的捕获、授权、持久化与验收环节。应同时报告 wall time、CPU/GPU 时间、峰值内存、网络/磁盘字节、教师调用和 API 成本，保留未知字段。只比较一个闭式 solve 与整轮 BP 是不公平的。

如果离线设计的编辑程序可复用，设一次设计多花成本 D，每次合法复用相对基线节省 S，则仅在 S>0 且实际复用次数 N>D/S 时，才有该口径上的摊销优势。若基底版本、特征分布或输出头改变导致重新搜索，必须重新计入 D。把 D 分摊给尚未发生的无限用户数，不能证明现实优势。

多用户可共享不依赖私有数据的程序、经许可的特征计算和同基底预条件器。但一旦程序需要重新访问用户轨迹、授权已撤回或工作区不同，复用应再次受当前用途约束。已保存权重能够运行，不代表来源许可永久有效；撤回许可也不等于已经实现参数反学习。

## 4. 对现有受限 Cell 算子的直接结论

可以优先研究三种不同能力：固定特征下的精确/正则化头求解、满足已知代数约束的算子重写、由 agent 提议但须独立验收的结构编辑。这些都能在适当子问题中省去目标网络 BP。HIA 可承接已经定义清楚的数值语义与编译边界，不能替代标签来源、泛化测试或目标选择。

这不自动覆盖学习新表示、长轨迹信用分配、不同教师的冲突、跨架构权重合并或任意循环图的稳定训练。闭式更新只有在假设匹配实际程序时才有效；在未知非线性图中照搬线性公式，会把未解决的优化问题藏进编辑 agent 的试错中。

本轮可关闭的是“最新权重编程工作是否值得进入候选路线”的证据缺口，以及一份可执行的公平成本比较口径。尚不能关闭“替代全部 BP 并更快形成 foundation model”的系统结论。后者需要真实协议下、相同泛化门槛与资源口径的完整测量。

## 5. 执行与覆盖声明

本轮本仓作者源码执行次数为零；模型下载、训练、推理均为零。没有用源码阅读替代 native 测试，也没有把第三方作者报告归入本项目 PASS。`SOURCE_IDENTITIES_V2.json` 是 11 文件身份清单；它不是整个第三方仓库的安全证明。本报告只发布短摘要、独立源码发现和本次推导，不再分发论文或第三方源码全文。
