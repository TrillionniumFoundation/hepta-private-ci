# 正式来源与读取范围

## 项目先行实现

固定研究提交cb92cd9bb7ab227bd66c457ec0dd6b32bacb736a：
docs/research/ndu_joint_law_r355/。
完整旧13758B原稿仍在THEORY_PEER_BUNDLE.json内authority/PROOF.original.md，blob4ff04f1225d461a56625a37449b4ac9b34d7d860；
已发布15062B版本blob488b4b8fe844ece87844937f6dfbd5829b78081a另有四项澄清。
source blob074e2408704f2f92cd6797b832e248decda3438f已包含共分位、μ/Σ、score/梯度/gap；
actual blobd1d79d8e36635fd726aa4dc6ed659df2019abc82保存211项实际。这一轮不重跑。

R373 source82db6b3d0ad5adb1070a61e0e4a0d8ebdeb47842里的ORIGINAL_PROFILE_SCOPE_ZH.md/O1是本轮沿用的原风险L2常数来源；其完整joint transition已含reward-cost+discount*continuation，C07/C08相关性反例已实际。发布主分支检索未命中不能当成研究分支没有成果。

## 本轮正式核验的经典出处

1. Giovanni Puccetti, Ruodu Wang, “Extremal Dependence Concepts”, Statistical Science 30(4),485–517 (2015).
   正式arXiv修订版v3（2025-03-10）：https://arxiv.org/pdf/1512.03232 。
   本轮读取Definition2.1、Theorem2.1(d)、Remark2.1(ii)及周边假设（检索视图350–512）；共同quantile对mean-compatible supermodular函数给最大期望，凸sum为其特例。平方在L2下满足所需可积性。本文自己的layer-cake+截断证明展开了有界与L2情形；未声称读取该文每一页。作者镜像另显示2026版，不把版本时间混同。
2. Dhaene et al., “The concept of comonotonicity in actuarial science and finance: theory”, Insurance: Mathematics and Economics31(1),3–33 (2002).
   https://www.sciencedirect.com/science/article/abs/pii/S0167668702001348
   DOI10.1016/S0167-6687(02)00134-8。本轮核正式出版metadata/abstract；未取得完整期刊全文，因此不冒称其具体定理全文审读。
3. Garud Iyengar, “Robust Dynamic Programming”, Mathematics of Operations Research30(2),257–280 (2005).
   https://pubsonline.informs.org/doi/10.1287/moor.1040.0129 。
   本轮核官方metadata/abstract中的rectangularity条件，只作为动态ambiguity背景；不能当作它已证明本文非线性原NDU递归。
4. Epstein–Schneider (2003), DOI10.1016/S0022-0531(03)00097-8仅核到官方摘要。尝试作者PDF路径返回工具失败；没有读取全文，不列为新证明的依赖。

未将文献中的线性expected-utility Bellman直接替代本文非线性风险；动态证明仍明确共同盒单调性、H递增和可拼接矩形conditional ambiguity。L2静态定理不需要风险边际非负；其动态用途需要。

## 本轮新增源读取

完整读取旧exact.py、law.py、ports.py、arithmetic.py、qualification.py、两个init及原理论/手推期望。
完整读取training_law.py blob67482e7c0fa2e59d43c9f976e9ff8fb27e6fb3f6、training_updates.py blob1200279374cac9897298dc594b0dd40d8a08d98f，以及executed_tool_calls.rs blob7434728e7e96bdf7f0abf927b278c1859c886919。
model.py stem family与training_meter局限由父节点给定完整审阅结果；本轮未重新全文读取，明确不计新增语义覆盖。thread-resume redaction事实也仅作为父节点提供边界，不当本轮源码全读。

新代码人工全文审阅与文字/成员pin接合；没有AST/import/候选执行，数值资格UNRUN。公开Git immutable只保源码/人工fixtures/范围文档，不含真实媒体、私有训练张量或H nonce。
