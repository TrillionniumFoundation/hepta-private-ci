# 两个固定 F32 字段的原消费路径复核

本包只准备下一次唯一离线读取，不自动派发。候选来自已固定的连续投影与原无标签保护检查，τ=1/2 已在此前执行中确定；新固定恢复需先逐字命中旧 payload/NPY/NPZ SHA，并取得 Root 核定的真实成功终态。旧 26 份 actual 原件与旧 ENV 丢失的历史保持，不用新执行冒充恢复旧运行时。

## 比较域

两种表示各有 parent、原 nonnegative residual、已保存 mixed-sign control、固定恢复字段。mixed-sign 不是 BP，Pocket scorer3 的 BP 也不是本 48 维字段的同域对照；匹配的 48 维 BP 仍缺。所有字段都保持其原 96 个 F32 词，消费中不改词。

384 行均为原 TRAIN。每种表示按原 354 条保护行、剩余 30 行和原 constraint role 单列。若原 current 与恢复字段的实际动作都遵守固定 sign，该保护集合的离散正确数必然不变；原错误继续保留不算修复。parent 另列，不能假定 parent 与 current 原动作相同。

64 流是已看过的旧诊断，每族 16 个独立 seed pair、每对两条镜像相关轨迹。原保存记录中已经有 old24 与五种 q 设计，直接解码这些 F64 hex 向量，不重跑过滤器、Gaussian 状态、生成器或 oracle。不得称新 holdout 或总体收益证明。

## 原算法与结果解释

source/original_score.py 的 score 函数体与两个保存原 contract 的 C.score 原文和 AST 完全一致：两行 F64 点积相减，严格 score>0 判为正类。这里没有获资格的概率化映射，不添加 sigmoid，不把 raw score 算成 Brier/NLL。输出正确数、修复/退化、动作翻转、raw score 与真值有符号 margin，以及精确计数比。

旧六字段×64流×五设计的 1,920 个保存分数逐位对照。每项都保存原值、新值、位相等和差值；不容差抹平差异，不因差异重选候选。NumPy 2.3.5、实际导入路径、build/backend config、原 3,503 文件运行时前后身份单列。只有实际全部相等才宣称历史位一致；完整 OS/FENV/后加载库范围仍未被概括证明。

## 先封存，再评价

先写 384 行 TRAIN 预测和 64 行暴露流预测，共 5,632 次 C.score，然后 fsync 完整 seal。TRAIN 是混合 JSON，预先字节读取和解析确实会把标签字段放入内存；预测函数不访问 label/latent 字段。旧 64 流评价 JSON 只在 seal 后语义解析。随后明确保存 448 标签行、5,632 payoff、角色分组和全部配对描述差值。标签不参与字段、τ、设计或阈值选择。

这只是终点潜状态 Z 分类消费，不是 ACT/ESCALATE、Call/Put、停止价值、金融支付或 NDU 的端到端实现。quality/production adoption 均为 false。

## 调度与保全

stage_package_once.py 只复制固定源、四个固定数据对象和新恢复 RESULT/外层回执，创建独立 namespace。runtime_probe.py 只重新检查原运行时身份和源 AST。Root 取得两者真实成功后，再签最终执行配置、runtime admission 与 source review，唯一派发 run_owner.py。

科学 worker 单 CPU、20/22 CPU 秒、512 MiB，28 秒协作截止、30 秒实际退出观察门；owner 44 秒成功门、48 秒 alarm，外层 H 50 秒。WNOWAIT 保留 leader，到同 PGID 清理后才 reap；退出后再核日志上限，最终总包包含 manifest/terminal。任何失败或 UNKNOWN 留原前缀，不自动重试。完整私有包需真实终态后另行字节归档入 Library，源包自身不预称已完成。
