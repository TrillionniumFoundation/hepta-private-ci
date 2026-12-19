# 动态 CE 来源范围与接口绑定

只读来源账本，不等于底层原件重新验证或运行记录。

## 原始论文

1. Detlefsen–Scandolo，Conditional and Dynamic Convex Risk Measures，SFB649 DP2005-006。
   官方归档 https://d-nb.info/1206827556/34 ，23页。
   实读§6 time-consistency/recursiveness与Proposition6.4；其risk最小化符号在本稿转换为reward最大化并自行证明。
   期刊DOI 10.1007/s00780-005-0159-6；不声称期刊与工作版编号/全文相同。
   EconStor链接返回浏览器防护页，未绕过；使用公开DNB原件。
2. Ruszczynski，Risk-Averse Dynamic Programming for Markov Decision Processes，作者2009稿。
   https://optimization-online.org/wp-content/uploads/2009/12/2497.pdf ，26页。
   实读§3递归与A1–A4、§5有限期条件、§6折现；A4正齐次不适用固定eta的entropic。
   发表DOI 10.1007/s10107-010-0393-3；未审其余policy iteration或勘误。
3. 搜索摘要不作数学证明；正文按明确假设独立推导，不依赖二手定理归属。

## 既有仓内稿与源

仓 TrillionniumFoundation/hepta-private-ci；
continuation前缀 experiments/multimodal_output_portfolio/control/continuation_20261217/。

| 文件/部件 | blob | 本轮读取范围 |
|---|---|---|
| ndu_canonical_source_review/NDU_CANONICAL_BRIDGE_ZH.md | 1d197431fdf8206e484fd130f4d109c3f46ed6a5 | §4–6，未重读原NDU论文全篇 |
| ENCODER_INFORMATION_STATE_NDU_ZH.md | c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1 | 全文 |
| MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md | bf5a6b0e6d7389d15662dbec03c76d02e0db9152 | 全文 |
| NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md | 9959c32740f3e41e7429a15c7121851f8e65da6e | §1–6，主要复用§1–4 |
| population_joint_entropic/POPULATION_JOINT_ENTROPIC_ZH.md | b51cea8aeb903ee71a202fc94aff217abdeb28ad | 复用已审全文/36cd7c peer，不重跑 |
| MONOTONE_TILTED_NDU_SOLVER_ZH.md | 3e72041e5071daa29d0b6c345c4cdb805d09255d | 全文 |
| codex-rs/hepta-bellman-operator/src/joint_entropic.rs | c674248f084d67d5691dde8d0e8f4042ca377ee7 | 全文，不compile |
| empirical_entropic_interval/empirical_entropic_interval.py | e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 | 复用自身冻结源，非本次执行依赖 |

Merton/positive-tilt按ref e8732f21ade84a250128a8cf9a8cb3cf168d1da7读取，其余按完整blob读取/复用。
没有修改上述字节。Rust的outcome契约是本节点净reward，并非任意owner值已经包含全局费用。
新owner adapter若仅评价完成unit值，必须保留自己的目标域；本稿不审该adapter源码。
Rust没有D/clock/reset/STOP动态字段，contract digest不能代替语义实现。

## 运行与非主张

本包仅新稿、固定整数检查源码及未执行计划，无AST/import/检查、H/native/VM/模型调用。
没有新总体样本、teacher/Natural36/TT/85/90重评；已有interval实跑仅收到ROOT身份摘要，不冒称独立复算。
不授予acceptance/promotion/生产authority；原None/DENY_ALL保持。
只create_blob保存候选，无tree/commit/ref更新。
