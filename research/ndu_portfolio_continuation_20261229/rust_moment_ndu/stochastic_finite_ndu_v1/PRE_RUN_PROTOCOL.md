# 预声明：随机有限 NDU 原生源码资格

状态：只源码、AST和身份核对；未编译、未导入科学模块、未运行native/参考/模型/训练。root及另一代理静态审查后才准备独立candidate+just fmt；格式差异与完整依赖freeze再次审阅后，由runtime唯一执行just test、just fix、build及本资格，不重跑旧门、不共享旧target产物。旧确定性probe与结果均保留。

新增源分为可审阶段：kernel+parser；probe+Rust五项行为测试；独立Python codec/reference/qualification与理论协议。核心直接调用已资格moment_ndu::evaluate、moment_ndu_enclosure::enclose，同一WorkControl/completed；无新依赖、无旧数学核改动。lib只新增private module及四个明确exports。

固定原生门：2MiB输入/8MiB输出、30,000ms/10,000,000单位；新图40层/4096状态/128层宽/16动作每状态/4096总动作/16384总atoms/128每law/10⁹总count每law，M≤4。源码上界7,319,558单位，不依据实际失败扩大。native每次外部45s，资格整体120s、1CPU affinity、512MiB AS；实际runner必须前置并读回这些门。没有Torch/自然模型/数据集或私有输入。

固定26个有效例：16个3层小随机图（linear/nonlinear×4整数seed×β0/0.1）；2个非零风险选择反转；2个同边际正/独立/负相关组合；4个同概率law变体（整体count×7、拆分、倒序、追加零count）；1个终端域边界；1个整数预算反馈小图。所有可行feedback政策完整枚举，预期36个Fraction精确评价+139个Decimal评价，共175。预算状态只属明确有限模型，不冒充真实owner执行。

固定22个拒绝例：末LF/CRLF/多记录/非规范integer，action和outcome声明不符，空law、总count超门、u32溢出、跨层、ordinal错、NaN、17动作、终端超域、-0、129atoms、总atoms超门、总actions超门、旧version、全零law、零概率非法后继、真实fee比binary64 R大一ulp。全部需要非零exit、无超时、stdout空；坏输入及stderr完整保留。

先收全部48次native原输入/stdout/stderr/每次RUN，立即追加NATIVE.partial.jsonl；写NATIVE_SEAL后才开始独立参考。Fraction配置λ=β=0；其余Decimal100，λ=0时独立sqrt/代数解、λ>0时320步二分直接exp/ln，完全不调用Rust核或部署数值解。每个参考保留全政策、全部状态值、动作继续值、mean/variance/rhs/root；每案写partial comparison。

数学包围门对Fraction无容差；Decimal采用1e−75的**参考比较余量**，不是正式Decimal舍入证明，也不把它加入native完整浮点上界。逐状态最优/选中完整政策与逐动作区间均核；真实根策略差≤报告gap。26案均要求gap≤1e−8，精度失败与value enclosure失败分开保留。

反转门要求β0原生risky动作严格胜出、β0.1安全动作严格胜出且动作区间严格分离；独立方差为0.9604。联合分布β0真值精确相等，不要求原生区间/选择逐位一致；β0.1原生区间严格按负相关>独立>正相关。count四变体须含共同参考值，输出区间允许不同。零count非法索引仍必须拒绝。初始声明失败、任何退出/partial/异常原件保留，不重调profile/阈值掩盖失败。

全部source/binary/input/output在资格前后核身份；正常输出只说明已知有限分布与数值接口通过。任何源/计数/资源门漂移均失败。最终报告明确0training/0natural_model_calls、DENY_ALL、无encoder/统计误差界、无连续最优或自然质量改善结论。原生20/12旧资格不重跑；此阶段不是确定性WAIT-tail约化。
