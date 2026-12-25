# 固定 Omni sampler 的有限概率与源码语义资格

这是执行前协议。当前阶段仅写源码、读原文件与 AST 静态检查；完整源码及身份冻结须经根代理审阅、预发布、逐字节回读后才允许一次正式资格。不会加载真实模型权重、真实 tokenizer、数据、targets 或 checkpoint，不训练、不安装依赖，不测模型质量或性能。

## 1. 两种资格回答不同问题

A 用标准库 Fraction 逐原子计算一个有限的 score 接线反例。B 在已有 CPU Torch 环境中执行固定原文件的真实函数体，使用显式 Spy 和常量 logits。A 不依赖 Torch；B 不把 A 的 Bernoulli 参数解释成实际模型输出，也不把 Spy 当作完整模型。

原 `generation_utils.py` 为 30,504 字节、SHA256 `3e1abbc12290bce9073dc1345d9557578cae90df898282a751d9b2ba4699a216`；`modeling_dream.py` 为 49,867 字节、SHA256 `15c22524abbb2d24b288663c6c271d67e70323fdeb7844678e95c6bd9136ef21`。后者只做来源与 `forward_dream` 接口绑定，不 import 或执行。原件保持不变。

## 2. A：36 个精确小格、144 个主原子

`Y1~Bernoulli(p)`、`Y2~Bernoulli(q)` 独立；p 取 2/5、3/5，q 取 3/4、7/8，均满足 q>max(p,1−p)。每对取固定费用 c=0、1/10、该格 p 的数值；再取 sampled-confidence、固定位置 1、固定位置 2，共 2×2×3×3=36 格，每格完整保留四个 (Y1,Y2) 原子。

在 sampled-confidence 中比较各位置所抽 token 自身的概率；该开排序域没有同分。Y2=1 时选位置 2，Y2=0 时选位置 1。交付收益 F=交付的 0/1−c，两个 proposal 都已生成；c 是本次完整固定费用，不是只对保留 proposal 收费。每格对参数求导时 c 保持固定，尤其数值 c=p 的格不会引入 dc/dp。

精确预期：E[F]=q+(1−q)p−c，完整两 proposal score 与直接联合概率导数均给梯度 (1−q,1−p)。只保留最终选中位置 score 的错误接线给 (1−q,1−c)，偏差是 (0,p−c)。四个 c=p 格恰好抵消偏差，必须保留，不能据此推成普遍无偏。固定位置的选择独立于另一个 proposal，完整与保留 score 均正确。全部 144 原子保存概率、导数、完整/保留 score 贡献、选中位置、费用和收益；规范化、零均值完整 score、三种梯度和解析值逐项精确相等。

这只是 36 个有限格的资格，不证明一般 MaskGIT 梯度。排序切换边界、非零参数依赖费用、活跃 confidence/encoder 状态链、实际模型的温度和支持变化均另有责任。固定原文件中，`DreamGenerationConfig` 的 `temperature` 默认值为 0.0（`generation_utils.py:119`），而 `DreamModel.generate` 包装器的默认值为 0.2（`modeling_dream.py:1093`）；两者是不同入口。这 36 个有限格不能直接证明任一实际接线的训练梯度有错。

## 3. B：原函数体的 9 个有限 CPU 用例

只从已固定原文件 AST 抽取 `top_p_logits`、`top_k_logits`、`sample_tokens` 和 `DreamGenerationMixin._sample` 的原 FunctionDef，保留 body、参数、原行号、原文件 SHA、各函数源码段与 AST 身份。编译抽取的 AST 属于未来资格执行；源码准备阶段不 compile/exec。不会 import 整个 generation/modeling 模块。

namespace 提供真实 Torch、F、distributions、typing 注解占位类型；tqdm 替换为逐项 yield 完全相同 range 的观测迭代器。Spy.embed_tokens 仅把整数 canvas 转为一维浮点载荷；Spy.forward_dream 只按已定 logits 扩展张量。它们没有词表查表、模型参数或神经网络。BOA 151684 的接受由这个无查表 Spy 明确模拟，不能称为实际 3-token 词表资格。

每个原调用在 `torch.no_grad()` 中执行，固定 CPU、单线程、每格种子 `2026122100+case_id`。prompt 固定全 0，MASK=2，普通固定 logits 为 (−2,3,−7)，只预测 MASK 时为 (−6,−3,4)。输入最多 batch 2、序列 6、词表 3；cfg=0、alg_temp=None、repeat/max-position penalty=1，除用例 8 外 temperature=0，不验证未列分支。

| 用例 | 配置与观察合同 | 预期 Spy forward |
|---|---|---:|
| 1 | entropy，新增 2、steps 2、block 2；完成两个 token | 2 |
| 2 | maskgit_plus，同尺寸与温度；完成两个 token | 2 |
| 3 | origin，新增 2、steps 2、block 1；原分支一次全局填充 | 1 |
| 4 | entropy，同分块参数；按两个块调用 | 2 |
| 5 | entropy，只预测 MASK；固定步骤结束仍有 MASK | 2 |
| 6 | batch 2、新增 2、entropy；原扁平 confidence 与首行 block mask 广播失败 | 1 |
| 7 | entropy、add_boa、新增 5、steps 5、block 2；空当前块仍强制 max(k,1)，观察块外改写 | 4 |
| 8 | 直接原 sample_tokens，正温度、top-p 0.8、top-k 2；注入 Categorical.sample 异常，原 bare-except argmax 回退 | 0 |
| 9 | entropy、新增 2、step_ratio=0；零 forward，保留 MASK | 0 |

计划合计 8 次 `_sample`、1 次 standalone `sample_tokens`、14 次 Spy forward；硬上限 25 次，超过即失败。不会为了接近上限添加样本。全部分支调用与回退次数分别记录，不把 Spy 次数称实际模型 forward 数。

用例 6 的 RuntimeError 是预声明的负语义用例；须确认异常来自原广播语句且保留完整 traceback、部分 canvas 与已完成调用。其它异常仍是资格失败。用例 7 只要求记录全部步的 before/after、块范围、当前块剩余 MASK 和实际变化，并验证空块发生块外改写；不预设 `topk` 在全 −inf 同分时选择哪个位置。用例 8 明确是受控 fault injection，必须记录一次注入、恢复原方法、无随机抽样消耗以及实际 argmax 载荷，不能声称原环境自然发生异常。

所有 Torch 用例保存开始/结束完整 CPU RNG 字节、forward 输入 canvas、常量 logits、真实 sample_tokens 输入/输出 confidence、token、全部 hook canvas 和原 histories；负结果不删除。浮点概率对照绝对容差 1e−12，仅适用于声明的 float64 小载荷；整数 canvas、位置、计数、RNG 和来源身份要求精确。不会调整容差或用例以取得通过。

## 4. 来源、运行与失败合同

固定已有 ROG Python 3.14.4 / Torch 2.14.0+cpu 环境。`ENVIRONMENT_BINDING.json` 记录实际只读所得解释器、原源、入口、关键 Torch 源/二进制与已审 Owner 的路径、大小和 SHA；这是明确列出的入口绑定，不冒称每个系统动态依赖均已封闭。未来执行前后均逐字节验证完整本次源码集合、这些固定依赖和 SOURCE_FREEZE，实际 Torch 版本/模块路径/CPU/单线程/无优化模式另在执行时检查。

外层只导入标准库与身份模块，身份门全部通过后启动唯一 fresh Python child。复用已审 Owner 的默认 SIGCHLD、单 waiter、同 PID namespace、WNOWAIT 真终态→Popen.wait 核码→最终 ECHILD 合同。180 秒内层等待、300 秒 H supervisor，CPU 200%、内存 2 GiB、nice 10；新输出目录 create-only，无自动重试。journal 错误锁存，不能阻断清理或被算作通过。

科学 driver 按 A→B 顺序，第一项未预声明失败立即停并保留所有此前原件；B 是显式阶段，Torch 不可用不能静默跳过后报整体通过。完整 inner/outer manifest 均排除自身；实际 OS wait、进程收尾、日志闭合、源码首末相同以及完整 inner 结果同时满足才可称外层通过。根代理还必须收集原 H start/status/read 的同 job 权威终态和完整 stdout/stderr；inner 或外层 JSON 不能代替上游真实退出。

最终原件包含 36 格 Fraction 记录、9 份 Torch 原记录、全部部分失败、函数段/AST 来源、环境观察、前后身份、inner/outer RESULT/MANIFEST、真实 H 收据。H private nonce 只在私有原件，不进 Git。未完成的阶段标明未执行；不得把计划计数写成实测。
