# 独立标准库有理区间内核规范

状态：静态源码，未执行、未 AST、未 compile/import。ROOT 是唯一 launcher。本包不含实际 HEADS，不选择新的训练候选，不修改已冻结 shared90 v1/v2 或历史 lower/upper。

## 1. 范围与证明依赖

interval_kernel.py 仅使用 Fraction、dataclasses、整数阶乘和资源计时。它没有 libm 指数或 tanh，没有浮点模型、NumPy、SciPy、Torch、求解器、文件访问或网络。浮点数只出现在资源计时接口；精确数值入口拒绝 float 和 bool。

主证明：
- STRICT_REAL_LAW_ZH.md：Git 61031c5a2c3de1d629a2dd49b22a97a58eff5df1。
- ERROR_DETAILS_ZH.md：Git e4a77a949ecd1c27cdda48e4efc9bb784e37083b；二阶矩必须用平方支持，补足误差归纳与分母下界。

两件均已从离线 Git 文本恢复到 continuous_policy_shared90_interval_research_v1，字节及 Git 身份相同。固定 Q128、Taylor k=1..32、8/1 次平方、Q80 固定 80 次比较。没有精度选项、自适应重算或提前终止。

## 2. API

| API | 用途 |
|---|---|
| Interval、exact、point、outward128 | 准确端点及向外格点，拒绝倒序、float和超8192位有理数 |
| positive_exp | tanh点≤176，除256再平方8次；softmax点≤3/2，除2再平方1次 |
| signed_softmax_exp | 正负softmax准确端点；负点取倒数，零点仍完整执行32项 |
| tanh_point | [-88,88]准确点，正指数单调变换和负号反射 |
| softmax5、node_bounds | 五个原动作，严格归一化，q=(1+11p)/16；每node15次指数 |
| physical_law | 原九节点73叶，STOP及chance 1/2、1/4 |
| quality_bounds | 全四行及三个非constant guard，中心化符号计算，三态结果 |
| inverse_point80 | 原h(y)=9y/8+y³/64，固定80比较和两端点符号 |
| aggregate_bounds | 原局部R，条件层除W，根层只在证明total=1时使用恒等式 |
| recursive_context | 七个inner和一个root，保留公开条件混合与root variance |
| head_bounds | 固定8×9×5准确preactivation，全部32κ/24guard和三个profile |

head_bounds 只接收准确preactivation数组。内核不能单凭该数组证明72节点来自同一115参数head。未来候选 admission 仍须独立核最终HEADS字节和F32词、box4、原72个state词的准确|h_i|≤1、budget/mask、同一115系数对全部原22-feature行的准确仿射计算、原catalog/group/payoff/κ/δ/γ、三角色ID/SHA及实际完整终态。缺任何一项不得登记新lower。实际Torch/F32执行law另行验收。

## 3. 舍入与支持

指数上端加入ceil(3·2^128/33!)。固定次数包含零点；logit两端相等也分别求指数。归一化为
p_L=E_L/(E_L+Σ其他E_U)，p_U=E_U/(E_U+Σ其他E_L)。
端点向量不重新归一为新策略。

m支持为[l,u]，s支持为[l²,u²]；variance是
[max(0,s_L−m_U²), min((u−l)²/4,s_U−m_L²)]。
V和rhs保持有理运算，mean/MV使用identity；implicit对rhs两端分别完整80步。原profile名字为 mean、recursive_mean_variance、implicit_cubic_q8over9。

原固定catalog给每组真实W≥1/32。源码核W_L>1/64、inner宽<2^-72、root及global宽<2^-68。这不保证quality符号分离；真正边界仍可unresolved。所有错误端点必须拒绝，不能交换后继续。

## 4. 计数及上限

Accounting cap覆盖既定三角色：

| 名称 | cap |
|---|---:|
| head / node / softmax | 3 / 216 / 216 |
| tanh point | 1080 |
| exponent menu / Taylor项 / 平方 | 3240 / 103680 / 10800 |
| negative reciprocal | 2160；实际按符号记录 |
| physical context / leaf | 24 / 1752 |
| raw quality / guard | 96 / 72 |
| recursive context / profile cohort | 72 / 9 |
| local aggregate / implicit aggregate | 576 / 192 |
| inverse endpoint / midpoint / bracket | 384 / 30720 / 768 |

计数是具名算法步骤，verification checks另计，不冒充全部整数运算。每个ledger有25CPU/40wall保护；外层launcher须覆盖导入、接纳、全部ledger和封装的整个运行，不能新建ledger续额度。

## 5. 功能验收的范围

check_functional.py仅执行合同中的45个功能记录，不读取原项目模型、checkpoint、actual HEADS、bundle或训练源。toy κ/δ/γ不进入真实候选认证，不替换原32κ。功能工作固定40指数、1280Taylor项、89平方、36local R、28端点逆、2240比较。

功能验收不消耗或取代未来实际三角色菜单。此包只交付功能调用的固定PROCESS；候选认证依赖待ROOT提供实际身份后另行冻结。准备状态不是正常执行结果，成功功能测试也不能单独关闭共享头、质量、Torch或global gap门。
