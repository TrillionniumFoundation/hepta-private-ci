# 作者静态复核范围

本记录不是独立同行准入，也不是任何实际训练/读回结果。只做源码阅读、精确原字比较、AST、JSON 和 ZIP 元数据核查；未 import 新源或调用任何 actor、risk、gate、reader、DS、H、云或 Git 功能。

## 新语义逐项检查

1. 新 contract 固定16轮、两步长1/2、32候选、33评价、固定 μ。源码中的 SOURCE_ROOT 与正式 task/source/output/key 全部一致；源模板留未知 executable/input SHA/MF 为 null，root flag 全 false。
2. `at_policy` 是离线 teacher-margin 提案，原 teacher 只作启发式，不等于真实argmax。两个候选共用同一 origin；accepted 只在两候选完成后决定。没有试错重启、clipping、动态增加步数或数据筛选。
3. `at_witness` 保留完整 own/own/optimal 三表，原 law/费用/cash/history/children 不变，固定μ initial 独立计算。所有风险见证复用字节不变的原构造器。接受不使用 gate 的强化 gain_lower，而只用 candidate.initial.proposal.lo > current.initial.proposal.hi。
4. `at_inference` 纯九维+mask+matrix，无文件/target/teacher/law/未来子节点输入。训练仍用原 byte-exact infer_current；新 saved 实现第三份投影/分数/更新检查。共享特征 alias 不能通过 per-node 参数逃避；这不构成 Markov 充分性或一般推理集成资格。
5. `at_saved` 不 import trainer、proposal、actor、risk generator，不求 isqrt，不求最优策略。它检查全部已保存分数、参数、候选、顺序、HOLD、固定来源，再对完全相同的保存 gate input 调用原 checker。唯一忽略字段为 elapsed_before_close_seconds。
6. 新 receipt 绑定 OUTPUT_MANIFEST；whole reader 每个文件完整读 SHA/EOF，并检查manifest/receipt自身的预算、特殊文件和额外目录。原H text及streams原字保存，Python int保留u64。训练normal由原INPUT/REQUEST重建，不仅相信NORMAL_EXPECTED摘要。
7. 原 ordinary J 的完整 producer原件全字保留且原 endpoint 与固定 W/head 身份相接。没有改原普通J接受门、没有新W/VJP/native/codec，也不把固定W策略学习写成联合W训练。

## 资源与异常路径

最多一个owned Popen child，先不可退款预留3个16MiB文件，再launch；fresh output、无automatic retry。父work/CPU信号进入失败路径；close绝对alarm kill owned group并os._exit，不能吞掉。若wait未确认终止，ACTIVE不提前清空。输出均O_EXCL，file和目录fsync、全读回；失败保留partial prefix而不承诺完整receipt。

static检查过程中明确补全了：source/install/actual各自namespace；成功receipt的whole manifest pin；saved原argv派生；父SIGXCPU关闭；child额外输出拒绝；whole目录特殊文件与空目录拒绝；真实整数编辑计数。这些发生在本新包冻结前，未修改7787、bfd325或原gate。

## 未执行与前提

运行时性能、原DS实际成功、独立DS reader、原extractor、完整新训练和独立保存验收均未在本包执行。没有以AST替代数学实际或以source pin替代原actual准入。16轮可能全部HOLD；resource/来源失败可能提前FAILED；合同不保证33次最坏child耗时总和可以在parent窗口内完成。

外部 `INSTALL_SOURCE.py` 只解包/AST/全字复制新源、source前后读回。其独立安装root不存在门、失败前缀、120+60秒及30/60CPU，不扩大训练预算，不执行项目函数。所有实例化normal仍需root审读和实际派发。
