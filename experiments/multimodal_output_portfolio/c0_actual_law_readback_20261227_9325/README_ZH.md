# 已保存 C0 条件律的精确有理读回

本包保存一次只读检查的冻结脚本与协议、实际 START/STATUS/LOGS 完整工具返回、RESULT、全部32个条件律和逐项有理比较，以及非凹性短证明。没有重新运行原科学实验。

唯一读回 job 1a2b8f15a3d-49c7-c39 authoritative succeeded、exit0、stderr0、输出完整持久。从既有 Joint 287466778 字节原档配对64个 scalar entries，得到32个 C0、4种固定律/算子，全部满足 \(27\min(w)^2d^2-16(hA)^2>0\)，h=1。最小差为 RESULT 中的精确分数；约25.847348114406998只是显示值，不参与通过判据。最大 sup 范数 Lipschitz 上界是精确分数 9007199254740992/9810854892000571。

原始 binary64 权重按精确有理数规范化，增量与系数解释为保存字值对应的实数。本批32个 raw 权重和恰好均为1，规范化没有改变这些律。结论是归一化字值实数参考的全实轴单调/收缩充分条件；不是原 native 浮点全过程的向外区间验证，不扩展已有 ABI 或 continuation box。

原科学 archive SHA256 694eef8f238212e8aebf9f01ffce19d0bcf838c51f36e9a6d1d83db3691cf75a，之前完整独立读回 RESULT SHA e6367b163d9a0c0fb2b6ca6cf1470775af299f73bedc62f2c687d193e585b08b。脚本核完整 archive 和原源清单，各项对到实际 native 请求/返回字值。大原档继续留 ROG，本包以精确长度和 SHA 引用。

成本包含 archive 全字节哈希及 metadata IO；新模型、native、codec、encoder、优化器、FD、DP、原私有目标源和 N7 目标读取全部为0。三个 normal 文件保留实际工具返回的完整字段；没有虚构未单独保存的 request 原件。START 自身含实际 argv、路径、job ID、once key 和运行端请求身份。

PUBLIC_MANIFEST.json 覆盖全部包成员（清单自身除外）。冻结源码、协议、两份结果及原 THEORY_ZH.md 逐字复制。NONCONCAVITY_ZH.md 是之后新增的纯推导，不回写原理论：饱和项的对称 continuation 给全实轴非凹反例；kappa>0 时负对角线局部严格凸。单调收缩不自动推出全局凹性或最优策略。
