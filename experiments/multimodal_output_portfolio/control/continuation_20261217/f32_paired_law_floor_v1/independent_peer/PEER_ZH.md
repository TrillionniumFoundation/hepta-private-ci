# F32 两次已保存树的独立配对数据审阅

结论：本次限定的数据核算通过。独立 reader 仅用标准库读取完整原归档、原始 JSON、payload 字节与 Fraction；没有导入或运行 ROOT reader、原模型、codec、DP/LP、exp/log、逆偏置或候选程序。ROOT 原 reader 和 REPORT 前后原字不变。

## 身份与新增闭合

完整新 ZIP 为 7,258,602 B，SHA256 `98943b9df93ac175a3919cbfdd1974b3443020467649f4b88ac31178b9796404`，48 个无重复普通成员、全部 CRC 与本地提取原字核同。实际 `INPUT.json` 与 ZIP 内 `run_01/input.original.json` 完全相同，Git 身份均为 `2f702e5af394b9373b058430809c7cc4b2054358`。新失败 manifest `56a099bcd940a974a17de23c2459430a34866a59` 的全部成员及总字节也已重新核对。

该实际 INPUT 精确绑定旧 failed59 XZ/ZIP、59 个成员及旧内部 manifest；本次分别核完整压缩流、ZIP/CRC、每成员 SHA。随后从其中 `train_candidate/tree_00..07.json` 及实际 payload bundle 读取旧 677d 树。旧 proposed checkpoint 与新 incumbent checkpoint 的完整 3,308,492 字节相同，SHA 为 `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`。

原矩阵 `65a2eaf2c33de1966550cf7c0e3637001e1339d6` 全字身份已核。独立对全部 584 叶验证 `old_count/1024 = chance × baseline_occupancy[variable]`，并从两侧已保存的 9 节点整数 count 表重建各 73 叶 count；没有重新计算 actor。原 32 κ 保持原值，旧逐叶质量与矩阵全部行的加权值一致。

## 配对数据结论

八 context 的条件路径 TV 依序为 `0,0,0,1/16,0,0,3/256,0`；相应 P08_25 的 36 叶 count 改变，P12_05 的 8 叶改变。固定等权 context 联合 TV 为 `19/2048`。该量使用完整 action/innovation 路径配对，未将不同路径合并。

每模态 152 个实际 payload 发生都完成 bundle 区间、长度及 SHA 校验；text/image/video 原始 bytes 和保存 quality 全部相同。audio 有 72/152 个发生的 bytes 与保存 quality 不同，对应 252/584 个叶引用。四模态的已保存 head 摘要各有 152/152 个不同；这是摘要观察，既不推出逐坐标差异数量，也不定位 BLAS、tanh、CPU 或其他后端原因。

对各 context、各模态精确核

`E_new[q_new] − E_old[q_old] = Σ(p_new−p_old)q_old + Σp_old(q_new−q_old) + Σ(p_new−p_old)(q_new−q_old)`。

所有 ROOT 保存的有理字段与独立结果相同。新保存 baseline 满足原 32 行中的 30 行；失败两行为 P08_25/video `−5119/6818365440` 与 P12_05/video `−8951/136367308800`。两者旧 margin 都为零，新 margin 全等于 law-only 项，content-only 与 interaction 严格为零。这里“law-only”是同路径配对的代数分解；没有建立特定后端的因果归因。

保存的 Q32 reward 期望也完成同样分解及 ROOT 字段逐项核对；它不是 entropic CE。本次没有新求 exp/log 或重复 CE 评测。保存的联合质量/费用关系亦由四模态已保存分数重新核算，但没有执行 codec 对媒体重新评分。

## 实际失败与审阅边界

原 verification 仍是 exit 1、complete=false、committed=false，失败于 `fresh baseline strict-law and content exact`；记载 8 initial、608 head、72 policy 返回，inverse 调用为零。本文的两项 floor 失败是随后独立保存数据分析，不能改写成原 runner 已执行该 floor 门，更不能当作一次候选求解或接受。

独立 reader 一次正常本地执行，exit 0，产生 46,889 条通过的布尔/有理输入形状检查（包含重复解析域检查，不是 46,889 个独立实验）。完整检查保存在 CHECKS.json；报告保留所有精确分数与来源身份。此次没有修改 ROOT 原件、科学源、候选、资源门或 Git ref。
