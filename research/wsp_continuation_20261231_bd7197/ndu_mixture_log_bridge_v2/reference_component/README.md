# Mixed-law NDU：原参考源码独审与固定 18 例

原始 8544 字节 mixed_law_ndu.py 已全文静审并按 Git 原字回读，数学和源码结论 PASS。没有导入或调用待测模块，没有执行 Fraction / isqrt 病例，没有模型、RNG、SDK、原生执行或 Git ref 修改。

本包把两个身份分开：review/INDEPENDENT_SOURCE_REVIEW.json 是对 Root 原参考源码的独立审查；FIXED_CASES.json、fixed_cases.py 和 ORACLE_DERIVATIONS_ZH.md 是本次新写的有限病例，尚需独立执行控制审查和 Root 准入，不能以本审查自签其已执行。

18 例预期为 13 返回、5 ValueError 拒绝。它们覆盖正/负 d、驻点恰在两端、beta=0、d=0、单点域、零根式、向外平方根，以及非凸增益和过松分离下界。最关键的反例有正的两个端点增益而中心为负；complete_gain_cover 返回的 upper 是全局最小增益的上界，不是逐点上界。

未来最小 owner 可复用已审固定有限组件的 1 核、5/6 CPU 秒、256 MiB 地址空间、8 秒异常触发和外部 10 秒硬终止语义。当前包没有实际环境、owner、admission 或科学请求，不可直接派发。必须保留全部 raw 记录、失败前缀、最终外部退出与成本起点。

输入支付均是独立手写合成有理数，未绑定真实策略的完整支付律。正的条件下界仍不授权真实收益结论或任何采用动作。数学先决条件和既有 R1 费用系数缺口在 prior/ 原字保留；这里没有修改既有定理或原参考算法。
