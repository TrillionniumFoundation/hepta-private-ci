# HIA 对 NDU 多模态训练与推理的作用及数值缺口

## 结论

HIA 对这个方案有用：它可以承载显式状态、缓冲区所有权、预算控制、权重替换和回滚，并逐步承载数值内核。当前固定源码与实际服务还不能把现有 F64 NDU 递归、20 块参数前向及 VJP 直接声明为已经完成的 HIA 原生训练系统。下一步应按同一语义逐块接线，先闭合一个可复验的浮点内核，再扩展完整生成图。

本次只读核查固定到 Hepta 提交 **e8e4620c38ddad64a57a8fc54aed027fb85b82b7**；同时记录 hepta-runtime main **ffc085a6bd719bad530e5b6ff3f2c7d221597a01**，并实际调用已连接服务的 HIA discovery/read。没有修改这两个仓库、启动新编译器或执行候选程序。逐文件 SHA256 与 Git blob SHA1 都经根独立核对，见 SOURCE_REVIEW.json；服务返回的完整 manifest 与 backend profile 原字单独保存。

## 1. 源码与在用服务分别有什么

| 对象 | 实际观察 | 对本项目的含义 |
|---|---|---|
| Hepta 固定源码 Core v9 | 54 个原语，16 种类型 | 类型为整数、bool、unit 以及 buffer/chain/借用视图；没有 f32/f64 算术类型 |
| 当前服务 backend | Core v1–v8，50 个原语，x86_64 Linux | v9 源码存在，不等于服务已经切换到该版本 |
| 服务外部 ABI | integer/bool scalar 输入，至多一个 scalar/unit 返回 | 本轮大块连续 F64 状态和梯度缓冲区需要明确的新入口契约 |
| v9 新增的四个操作 | u64 大小端 load/store | 可以搬运保存权重字；搬运 IEEE 编码字并不执行浮点加乘 |
| binary64 原生模块 | 十进制解析与最短 roundtrip 格式化 | 使用整数算法处理浮点编码字，不能据此推出已有浮点算术 Core |
| 当前服务 self_hosted 字段 | false | 仓库独立自举构建与当前所选服务生产者须分别验证 |
| 当前服务 runtime imports | abort、calloc、free、malloc、memcpy、memmove、memset | 所读 profile 没有提供神经张量/GPU 数值入口 |

这里的“没有”限定于这份完整原语表、类型表及当前选中 profile。整数语言原则上可以实现定点或软件浮点，因此不能据此宣称 HIA 无法实现 NDU。反过来，语言原则上的表达能力也不能替代实际编译、数值误差、性能和部署验证。

原始来源：

- [Core v9 opcode catalog](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/hia-opcode-catalog.v9.json)
- [原语生成与类型集合](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/hepta/hia_opcodes.py)
- [语言及后端注册表](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_LANGUAGE_REGISTRY.md)
- [binary64 parse](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_AGENT_BINARY64_NATIVE.md) 与 [format](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_AGENT_BINARY64_FORMAT_NATIVE.md)
- [显式 machine plan](https://github.com/TrillionniumFoundation/Hepta/blob/e8e4620c38ddad64a57a8fc54aed027fb85b82b7/docs/HIA_AGENT_MACHINE_PLANS.md)

## 2. 最小闭合单位：实际加权 C0 内核

当前 NDU 研究已有保存 raw weights、实际增量、原生加权回归、cubic 与递归 CE 的固定链路。HIA 首个数值单元应复现这条链，而非另建一个整数演示替代它：

\[
p_*=\frac{w_+}{w_-+w_+},\quad
m=(1-p_*)v_-+p_*v_+,\quad
Z=\frac{v_+-v_-}{x_+-x_-},
\]
\[
(1+\rho)u+\kappa u^3=m-A\tanh^2 Z,\qquad Q=u-c.
\]

完整输入应同时保留权重、增量、两个 continuation 值、系数、费用、时间约定和对应字节布局。已有原生估计器输出的 covariance、cross moment、conditioning 与 residual 也必须保留；不能将协方差直接写死为 1。求解器输出 u、残差、分母 D、局部偏导和拒绝原因，供上层原图接入。

这里有两条实现路线。

**优先路线：明确扩展浮点数值契约。** 先定义 F64 基本运算、比较、转换、load/store 的精确含义，再贯通 checker、参考执行器、直接机器码后端与入口 ABI。需明确舍入模式、subnormal/FTZ/DAZ、NaN/Infinity、signed zero、溢出、FMA 是否允许，以及编译和执行端对这些条件的处理。不要默许 reassociation 或 fast-math 改变旧结果。tanh、exp、log、sqrt 需要独立数值合同：输入域、输出域、误差界、失败返回以及实际使用的近似实现。新操作和 schema 版本应由语言注册表正式分配，本文没有凭空宣称任何新 opcode 已存在。

**备选路线：使用现有整数 Core 实现定点或软件浮点。** 这在表达能力上可行，但会引入新的缩放、量化、舍入、饱和或异常语义。它应作为独立数值 profile，与保存的 F64 原图比较，并重新核对单调性、值域和成本。当前稿件没有完成这项实现，也没有测得它比现有原生内核更快。

## 3. 梯度与权重事务如何接入

正向 C0 可用隐式微分得到 D=1+rho+3*kappa*u²。随后把保存增量下的两个子值偏导、系数偏导与 law 参数导数接回原图。原语正确只覆盖局部；需要在原图上核验参数块归属、shape、别名、边界/reset、共享状态以及全部梯度返回。

本轮已完成的 Walsh 实验有 20 个参数块、826119 个 F64 权重字；另一路 Dense 候选有 22 块、2056135 字，首次完整资格验证仍因记录墙时未完成。两者的参数布局、模型语义和验证状态不同，不能互换结论。HIA ABI 必须绑定对应布局与模型 identity。

权重编辑应使用隔离候选、同一输入和预算、完整评估返回以及代际比较条件。原字搬运、增量 patch、回滚机制可以先用整数/缓冲区契约实现；“可以改字节”与“改动提高全局 NDU 或自然输出质量”是两项需要分别证明的能力。效用系数若也随状态或参数改变，需同时报告共同参照尺度，避免把评价尺度改变误记为质量提高。

## 4. 训练与推理的实施顺序

| 阶段 | 交付 | 验收 |
|---|---|---|
| 数值语义 | 明确 F64 或独立定点 profile、异常与 ABI | 参考语义、checker、后端和服务发现一致 |
| 加权 C0 | mean/covariance/Z、cubic、费用位置 | 原始固定输入、完整中间量与拒绝路径对照 |
| 递归 CE | 支持原 log mass、稳定 log-sum-exp | 保留质量偏移，不用算术均值替代 |
| 参数前向与 VJP | 原20块或22块布局的完整图 | 原固定模型的前向、独立导数检查、所有块梯度 |
| 自然多模态入口 | encoder、缺失模态标记、belief、reset/age | 可追溯输入与保存 embedding，实际 hard output 评估 |
| 动态组合控制 | 资源分配改变联合生成动力学，路由与生成参数分离 | 相同总预算、跨模态一致性、外部质量及全局 NDU 同时报出 |
| 生产接入 | 选中服务 profile、target、worker 与恢复 | 实际发现和执行，故障/回滚及真实成本 |

HIA 可以把 agent 提出的优化方案转成显式 machine plan，并验证该计划是否保持既定语义。它不会自动解决 encoder 信息充分性、效用标定、最优控制离散化或训练全局最优性。最终要闭合的是同一目标、同一数值语义和同一预算下的实际链路。

## 5. 当前 blocker

数值 Core/ABI、原图浮点前向与反向、目标硬件成本、服务生产者切换以及自然多模态收益仍未闭合。本次完成的是具体能力核查和实现边界，不把它写成 HIA 原生大模型已经交付。整数控制层、数值内核与生成质量三条工作可以并行推进，但每条结果都须保留自己的固定输入、版本和实际执行证据。

本轮数值布局与执行状态的固定来源：[Walsh 结果及源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/099f1a6410d4b04d7535d02dd65da89828c4e5a9/experiments/multimodal_output_portfolio/walsh_native_ndu_real_tree_20261226)；[Dense v3 原失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/099f1a6410d4b04d7535d02dd65da89828c4e5a9/experiments/multimodal_output_portfolio/full_initial_probability_field_20261226/fulltree_linear_qualification_v3/first_qualification_v3)。
