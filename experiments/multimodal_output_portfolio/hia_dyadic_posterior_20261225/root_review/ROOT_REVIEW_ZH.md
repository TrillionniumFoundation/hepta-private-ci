# HIA 二元后验原语：根静态审阅

已阅读实际 HIA 源、五个 Python 文件、functions.exec MCP executor、数学说明和固定执行协议，并对全部 15 份发现原文逐字校验身份。当前 root 的具体读审范围见 PREFREEZE_READBACK.json；完整通用 Core 语言参考不在本次重新逐页阅读范围。尚未执行 host 准备、HIA import、emit、独立证明或 evaluate。

## 数学与原语范围

两个 u8 输入先由原生入口检查是否都不大于 16。正常分支用五个位选择精确计算 n=p*l，再计算 w0=(256+n)−(16p+16l)、d=n+w0。由于正常域中 w0=(16−p)(16−l)≥0，所有中间加减都在非负 u32 范围；倍增和最终打包也无环绕。n≤d≤256，n+512d≤131328，低/高两个 9 位字段不重叠。零事件恰为 (0,16) 和 (16,0)，域外哨兵为 bit31，与所有正常输出分开。

本 profile 的两条正事件似然严格互补，不能当作一般二元观测核。输入是 dyadic 概率，后验 n/d 可以是一般有理数；约分和 Fraction 解码在 host 执行。HIA 函数只返回两个整数的无损打包，不具有浮点除法或 400 维物理算子的含义。

## 固定资格与来源绑定

固定 workload 包含全部 289 个域内 count 对及 56 个域外 byte 对。14 个 host 类型拒绝只检验本地调用边界，不是 MCP API 拒绝测试。准备阶段保存原请求，严格拒绝 bool、float、负数、超出 u8 及其他类型，再重建直接整数乘法 oracle 并与已冻结 workload 逐字比较。

同一 ELF 同时用作 baseline/candidate 两个角色，各有 345 native 与 345 VM 返回，预期合计 1380 个实际返回比较。它没有独立优化对照，不能用相同 artifact 的运行时噪声声称速度收益。只读结果核验器先保存每行原结果再检验，逐一核原参数、ABI 类型、打包字、类别计数、子进程返回和工作矩阵。

MCP 请求按真实返回的 artifact/context 引用接线，不推导引用 URI。源码 artifact、候选 canonical Core、原 object、最终 ELF、build、三类 verification receipt、独立 lowering evidence、五条 SMT 查询、measurement 与成本 ledger 都有明确来源关系。Core identity 的反身性、同实现 encoding 再导出和独立 native refinement 各自保留范围。后者仍以实际五项 SAT/UNSAT 结果、独立模型及 caller/loader 假设为准。

## 实际执行边界

context 的 1 candidate、256 MiB、native 30000 ms、总 180000 ms 是正常准入请求，尚不表示服务已保留这些资源。外部未知成本保持 null。functions.exec executor 在工具调用前保存原请求与唯一 stage key；unknown 只允许原请求身份的观察，已有 completed/rejected 时不重复提交。源码不包含 adoption 或服务 profile 更新入口。

在最终 manifest 与已阅读字节一致、完整 Git 发布并回读之后，可以进行冻结的第一次 host 准备及正常服务准入。后续每一步必须根据实际返回决定；当前静态审阅不能替代本次编译、证明或评价结果。当前未发现本整数原语与固定协议的数学接线阻断项。
