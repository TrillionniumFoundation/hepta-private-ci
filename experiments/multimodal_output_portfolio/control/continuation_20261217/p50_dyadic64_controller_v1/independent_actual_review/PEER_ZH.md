# dyadic64 控制器实际产物独立保存数据审阅

## 结论

当前固定 677d 目录的两种控制器域通过本次 3,660 项保存数据/有理数核验。16 个根、22 个使用列、6 个双列根，对成功均匀票和全部预动作错误选择 A 两端分别给出 32 个完整 law；原 32 项 per-input 条件均值 floor 在每域、每端均成立，共 128 个质量不等式。没有重新运行 controller、模型、LP/DP、exp/log、随机采样或远端任务，没有新候选。

本结论限于已保存模型目录、公共观测/feature 别名、声明的随机接口和相同费用口径。未验证真实均匀源、实际 source 费用、活体 T/codec 调用或共享 115 词的实现，也不转移到新 55 权重 583913。

## 新 actual 身份

本地目录为 p50_dyadic64_controller_v1/actual_local_one。完整七件原字身份及 manifest 全部核同；六项 listed＋manifest 自身，总量在 REPORT.json 的 inputs 中逐件记录。

| 文件 | 已给实际 Git 身份 |
|---|---|
| CONTROLLER.json | 5134783afdd839794434024af0771bb0d59fca6b |
| AUDIT.json | b460be3b18021b5272352b6216726839f1e74013 |
| RECEIPT.json | c1c0303218d4df7ef410a604268d07931506d7c6 |
| SYNTHETIC.json | d7e53b6b93969a875539a8a2fa65968790212c39 |
| ARTIFACT_MANIFEST.json | 44009b4519deb0b825ef6c2ffa6de0003f4877ea |
| source.original.py | 88071665c31c0f1c77e2c75dcc09503e9dd40dff |
| input.original.json | 39a61a89bf5835be5bcf373d5c95eda8e33b10eb |

本审阅独读这些本地原字并计算上述身份；不将 computed Git 身份自动称为新 create 操作。SOURCE/INPUT 与已审 final 842 行版全字一致；本次只读取相关函数文本，未 import/调用源。十二份固定输入全部按 size/SHA/Git 核同，原 archive 只核完整压缩字节 SHA，没有重复解压旧 59 或宣称重新验证原始目标质量。quality 与 exp 系数分别沿固定 mapping 和已审缓存。

## 实际法则核验

1. 每个使用列的 9×5 counts、sum16、每动作正质量、count≤10、全部有序对 2k_i+k_j≤22 全核。原始目录 ID/counts 原字相同。由 counts 直接重建 45 occupancy；每个新 law 的原 E/F 全行（含公共/feature alias、minmass、原四质量）成立，全部 73 叶正概率且质量和为 1。
2. 6 个非平凡根的 p64 精确为 ceil(2^64 p*)/2^64；10 个单列根没有伪设 2^64 阈值，source_call_cap=0。全部可行概率段由四质量重新求交，恰为 [p*,1]；错误端始终完整 A，非丢弃该回合。
3. 给定某个公共 root，完整 law 为 (1−ε_c)·success+ε_c·A，任意 ε_c∈[0,1]。两端可行使四均值在该段可行；原 root prior 始终 1/8，没有对 source success 重条件化。root-dependent ε 不因此改变总体输入权重。
4. 288 个节点后验分布按 π_j·reach_j/reach 重算，动作概率按后验混合重算，均与保存值相同。同观测别名的后验与行为概率一致。持久列 J 一次选定后沿整回合使用，独立逐节点重抽不能替代它；单一 J 也不要求每个 seed 自己满足原 κ。
5. 两端质量和 cost 分别用完整叶 law 对固定有理质量及缓存指数区间加权。两个域的八个条件 cost 先以 1/8 聚合；没有平均 CE，也没有把 exp(E[R]) 当作 E[exp(R)]。
6. 全部原始混合 cost、两端 cost、Δ/L 修正、保存 CE 下界与旧上界差均以 Fraction 复算。A 的严格区间 cost 大于 B，故全部错误端给任意 ε 家族的最坏 cost 上界；不是仅抽了某几个错误率。

## CE 与费用声明

| 域 | source 成功均匀时的 gain 下界 | 任意 root-dependent 预动作报告错误时的 gain 下界 |
|---|---:|---:|
| public_history | 0.035099638404313516 | 0.034892153765653446 |
| actor_feature | 0.03492857688206637 | 0.03487498093161264 |

这些是旧保存指数/CE 区间推导的有理下界，不是一次新模型实验结果。每个下界再扣路径费用上界 1/32 与两次 2^-32 余量后仍严格为正，准确 Fraction 均在 REPORT.json。实际费用仍 null，不能把“允许的费用上界”当作已测运行费用。

条件均匀必须对每个已准入公共 root 成立；给定完整预动作结果（成功/错误及票值）和后续公共历史，原动作 4-bit 票保持条件均匀，原 action-conditional 物理 chance 核也保持原样。带偏成功源、与未来 chance 或动作票相关的源、无限不返回的来源，不在这里的 law 证明内。

## 功能证据与计量

保存 SYNTHETIC 的 1,533 个动作区间端点、42 个 64-bit word 边界、208 个报告错误/畸形结果标签、64 个 signed 畸形标签、99 个拒绝标签均与固定 counts/阈值/已审源的有限案例目录相同。本 reader 只计算预期边界整数并比对记录，没有调用 begin、act 或 synthetic_checks；没有枚举 2^64 个票，更没有用功能例子证明均匀性。畸形输入日志把类型序列化成文本，部分文本同形；对应类型解释须结合冻结源码的固定案例顺序，不能单凭一个字符串声称独立恢复其运行时类型。

计数阶段不同且符合源码发布顺序：AUDIT.checks=743178，成功输出容量门后 RECEIPT.checks=743179，最终 output_namespace 门后 stdout 应为 743180。ROOT 正常取得的 exit0/743180 与此一致；本 reader 未另行抓取外部 stdout。保存 receipt 的 CPU 3.237350657s、wall 3.242537026s 是 publication 前数值，不能冒称含最后全部出版时间；256MiB 是进程 AS 界，cgroup_limit_claimed=false。

独立 reader 一次正常本地数据读取 exit0；REPORT.json 保存全部检查、原字 pins、16 根两端精确结果和四组净界。观察到的 controller 功能结果只属于 synthetic 保存数据；实际一般递归 R、真实观察后的 T 接线、隐藏目标不可见性等仍要由后继 caller 单独验收。
