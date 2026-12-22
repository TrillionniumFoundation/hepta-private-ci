# R19：原生修复、N7 原件闭合与 N8 动态控制执行

本提交继续同一研究任务；它保存已完成的具体修复、完整证据和正在执行的 N8 请求，不将开放的研究问题写成已完成。

## 已验收的产品变化

9 个实际产品文件：Git 环境隔离、保持 SQL 字面量/引用标识符身份、技能顺序一致性、持久化 plan 与实际队列完整绑定，以及相应行为回归。01/02 的 V2 原生门为 67/67，03/07 为 43/43；各保留旧实现三个指定语义失败。第一次 01/02 的 66/67 失败由错误测试假设导致，完整原件在 v1_failed，不删除。

两个成功门均运行 required just fmt 且退出 0，最终源字节未变。该命令实际输出没有选中文件；tools 的 Python 不在选择范围，因此这里没有 Ruff 通过的主张。输出捕获上限、总 wall deadline、有限 iterable 和部分子进程启动归因仍按具体范围推进。

## N7 完整原始内容

warm 41 件 / 15,960,959 B，cold 37 件 / 15,811,423 B，已正常 Git 回读。大型 checkpoint 采用完整 N6 原件 + 实际 207 个 N7 F32 事件无损重建并核对完整身份；部分 cold 内容以完整身份与已接收 warm 原件复用，来源写在 ROOT_COMPLETE_ORIGINALS。8 个 cold probe ZIP 比 warm 各少 4 字节；152 个媒体成员 / 1,917,632 B 全部相同，仅 proposal 统计有差别。只读压缩运输不属于新模型训练。

## N8 理论与实际入口

当前费用下，8 个 root STOP 支付高于理想完美 refinement 上界；质量下限及共享策略约束仍须满足。441 个反事实 count 菜单中 225 个原条件可行，最优 mean/NDU 选同一端点；一对偏好反转见证不等于胜过最强均值候选。共享网络只有 115 个可写 policy 参数，不能把逐节点独立控制直接写回。

最终 v3 保留实际 N7 外层 I100 和内层 no_grad，逐路径核对全部4+d次发射，包括后来被覆盖的媒体。v2 的禁止外层 inference_mode 已明确撤回，历史 v2 未执行。ROOT 已启动 desktop 原作业 1a29bd361a0-d253-791f，请求身份 ce8c789a48a16751bd651209254b10895bdbdb7c43874b3558872ad5c657e76a；本提交冻结时最新观测仍为 running，尚无候选成功或 cold 通过的声明。

## 全仓审计范围

固定 20b364b 快照完整树差异为 1,792 新增 +17 修改 +0 删除；正式路径覆盖3,363。总分母14,428及剩余11,065是基于既有完整基线与新差异推算，同子树未重新 census。随后 main133f184 又前进60提交，只有截断 API 观测，未假称完整审计。LM19-01发现非空短reference因zip被静默截断，修复/行为测试仍在进行。

## 计算入口

ROG hepta-compute 的实际 Colab evaluate 显示 tomas CPU ready，未占用其他账号现有 runtime。私有输入必须走 CPU/60s private contract；public-ML profile 与私有输入不兼容。此就绪记录不是分配保证或已完成云任务。

## 入口

- 仓库根 NDU_OUTPUT_PORTFOLIO_STATUS_ZH.md 是完整当前说明。
- audit/B67_01_02/v2/ROOT_ACCEPTANCE.json 与 audit/B67_03_07/ROOT_ACCEPTANCE.json 给出真实产品门。
- n7/warm、n7/cold 保存完整原始内容及接收来源。
- n8/math/N8_DYNAMIC_PORTFOLIO_METHOD.md 是更正后的当前数学报告；math_v2_history 为原历史内容。
- n8/v3 保存最终四源、输入、载体、peer、ROOT 准入与真实启动身份。
- audit/main_20b 保存完整树和正式覆盖；audit/main_133f_observation 仅为随后观测。
