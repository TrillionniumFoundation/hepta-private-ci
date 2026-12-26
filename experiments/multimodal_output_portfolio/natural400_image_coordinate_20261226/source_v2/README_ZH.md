# 多个缺失图像坐标：独立源码草案

本包仅给有限候选、F64提案和严格区间验证的数学与纯函数。没有导入模块、AST/compile、数值、银行、模型、codec、资格或新h作业；没有修改Git tree/commit/ref。

## 当前交付

- image_coordinate_proposal.py：固定4坐标、最多2步的每步1025项完整扫描接口，复用原constant_image_proposal.py；调用者仍负责逐返回保存和真实来源认证。
- image_coordinate_exact_gate.py：固定128bit dyadic/32项Taylor、完整正余尾/倒数向外界、精确当前/候选/历史8行和原B字的独立门。
- THEORY_ZH.md：有限实数候选问题与非下降证明、F64与codec界限、累计舍入界、逐叶动态充分条件。
- PROTOCOL_DRAFT.json与QUALIFICATION_PLAN_DRAFT.json：明确计划上限和后续需要冻结的资格。

constant_image_proposal.py是已发表常数v2所用原字模块，SHA256 24d5470e9961d336b15e628be65fe29df9d82ddd93318af2baf9b22305185844。它不在本包执行。本包不是完整自然训练runner，也没有伪造实际基线准入或已有结果。

## 后续运行前必须闭合

1. 用已保存常数v2完整实际结果/原件和正常终态恢复其selected owner；若拒绝候选，应恢复原C。当前root报告常数v2已exit0，但本包不据口述构造owner或新的B。
2. 绑定原C的8个exact gross/fee及原固定B的F64字；二者是不同数学对象。初始/每步实际static8完整生成、保存和目标读取顺序仍受原Bank门约束。
3. 完整调用适配、实际owner/codec验收、两步预算、精确全部计数、归档和采用门须写入独立运行闭包。不得只调用纯selector就发布权重。
4. 固定少量新资格、确认全capture/frame及raw-byte上界。512MiB/360秒现在只是资源提案，不是已证明足够或已获得运行准入。
5. 原constant-v2源码、负结果、任何失败和旧预算不改。所有新增实际工作另计，不重放旧资格。

已有常数v2源发布commit：e53ea83617528d1641c59ed4a9a05eb4bdb0c3a8。原完整packet f4a4d79a9faa2ed5ec63d4e5c243cc42740f49a1及handoff21f2d1c3735b6d33c6c08a6ba4f2788e00887c39保留。本草案坐标/步数早于新RESULT读取固定；不根据eval或新实跑结果改变候选集。


## r2 固定纯资格入口（仍未执行）

新增18组完整可调用资格、独立有理数degree64参考、受限child及单次outer。原三份数值模块逐字保留；仅THEORY修正512bit保护口径、明确父接口适配和回退。它不启动后续自然pilot。

根完成真实Git publication后，唯一CLI由执行目录PLAN_FIXED绑定：

`/usr/bin/python3.14 -I -S -B execution/supervise.py --commit <真实publishedcommit> --executor-manifest <新清单SHA> --publication <真实publication回执> --output /home/qian-qi/work/ndu-natural400-image-interval-29c21622-20261226-v1/first_qualification_v1`

outer会用-I -B启动实际child，以允许原NumPy-dependent typed retainer，4线程变量固定1；纯资格本身不用NumPy数组或数值模型。1CPU/1GiB、60秒cooperative、120秒child wait、180秒outer预算、210秒normal operator、64MiB raw/128MiB science ZIP/256MiB outer ZIP。此完整合同尚未分配或执行。首次任何未知/失败保留原key/目录，不换名重跑。

固定18组计划9428个定向整数除法返回、4354个series stage、138个dyadic前缀和6个gate汇总前缀；135个enclosure正常返回与136个已算完整答案前缀不同（含1个retainer中断）。五个入站拒绝与四个回调注入均单列。201次资格keep之后实际child另存完整返回并批量读回202份；不通过重复扫描每个capture制造O(n²)代价。

新增纯组未运行，不替代原7常数码资格、实际codec、selected-owner恢复、全8模型或HIA ABI资格。当前完整多坐标自然运行器尚未交付；不得把本纯入口当作它。
