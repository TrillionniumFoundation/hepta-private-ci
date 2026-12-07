# Root 独立审查：原生 26+2 population 子步

审查基线为受验源码 aec74d46050227e60b9cbfc11abf8af452cc9784，
对应 codex-rs tree f1a5d29c2a0acb0e228fac4e8c5cd24ed13fe662。
本地交付 f8f81d91683b1e5c8bb7900d64bd9a507138232d 只在该来源上增加证据。

已独立读取新 kernel、3个测试、真实 trace runner、Fraction oracle、数学说明、
完整 ORACLE_RESULT/NEGATIVE_CONTROLS、原始 Python backend、capture observer、
INPUT_MANIFEST/CAPTURE_RESULT、调用链报告及实际完整测试日志的SHA和关键原文。
本审查没有重新跑实验，未将独立阅读称作新一轮资格化。

## 来源与实际执行

capture 加载固定 TABLES 和三个原始 parent 的 selected 参数、原 train_x 前四行。
source adapter 只替换构造器/固定常数；原 forward、rate32、step32、solve32 算术
未改。观察器复制 rates/solve/state 后返回原值；plain/observed 的 features、
prediction、final_state 逐位对照成立。它没有读取训练目标数组或选择 fresh 数据。

Rust runner 从 reset 自己推进96条40-step状态链，实际使用录得的 rate bits，
并非把记录的 after 直接装入state。before/solved/after三处逐位对照以及
trace身份/长度/顺序检查阻止这种“只回显轨迹”的混淆。它仍是固定rate tape回放，
没有实现重新计算feedback/tanh/exp的全原生模型。

实际 Nextest stderr 67,662B，SHA
baa0ec577f574a991904d4519a0663d27c9722e2ff65e47248c4041d3144abe0。
原文为439 tests across4 binaries，439 passed/0 skipped，9.508s；三个新增测试
均有实际PASS行。固定数组828B trace是payload大小，不是完整栈/RSS承诺。

## 数学与实现检查

K=D-E，非负rates及顶端up=0给出每列off-diagonal之和严格小于对角元。
K^-1=D^-1 sum(ED^-1)^m≥0的因子顺序正确。由
1^T R + h d0 e0^T R=1^T，joint active/escape映射的列和为1。
加上非负、精确和为1的dyadic reset及age copy，扩展算子在全部有符号差分上
L1不扩张；并不要求实际浮点差分质量为零。

rho使用未舍入的精确 K，而非native已舍入diagonal。
qp/q0/q1分别捕获reset+active写回、age copy、escape的剩余偏差。
因此eta=(||rho||1+||qp||1+|q0|+|q1|)/2能同时覆盖solve及postsolve；
精确质量恒等式的符号也与实际减法一致。此前只算solve的做法不能代表整步。

消息界osc(c)*eta+|mid(c)|*|mass drift|从分解c-mid(c)1直接得到。
常数observable c=1时osc=0而实际质量漂移非零，给出真实轨迹反例。
多步sum eta适用于同一rate tape，由L1不扩张归纳；它不是另求全局有理长链，
也未覆盖反馈改变rates的额外误差。

Fraction oracle以整数商余重建RN-even，含subnormal/非零下溢/tie控制；
从原rate bits另解每步精确K，不借用native pivots作为数学真值。
正常1470720个舍入操作与898560个值核验、counterfactual附加331/181计数分开。
1098个自然solve-only低估及3840个非零step mass drift与原结果一致。
人工加1/4的负控明确标记非native执行，不混入真实失败数量。

## 结论边界

未发现上述固定来源、算术、完整局部残差界或其同tape累计推导中的阻塞问题。
这是显式新population-step profile，AuthorityPosture仍为DENY_ALL。
输入域检查可保守拒绝实际质量≤2的边界值；没有声称所有合法值必成功。
负零的实数解释与实际before/solved/after位对照用途也需保持区别。

仍需连续Bernoulli/tanh/exp误差nu、全原生闭环、通信进入反馈的界、任务margin/
fresh效用及真正授权的模型发布。既有PenPhase或PopulationAge规划标识不能替代
这项实现。debug kernel片段计时不能与完整Python forward或训练时间直接作speedup。
