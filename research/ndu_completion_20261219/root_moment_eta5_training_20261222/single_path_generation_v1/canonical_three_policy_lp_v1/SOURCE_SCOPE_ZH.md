# 接线、冻结状态与精确费用范围

本包只有一个二维有限目录内核、12个固定代数例、真实六组的无数值变换字段投影及固定计划。没有新执行器、Owner、HTTP、NPZ loader 或模型接口。作者未执行资格或实际求解；所有 actual 结果保持 null。

## 原件与投影

Root 正常 ref 3877f1a5564515c334e349b77dc750515c9d65c7 的 SIX_CONTEXT_REWARD_INPUTS.json 完整读取 115267 B，SHA256 0026a53657bb798832f42b69da347899556aac178c287485de04ef66e3e85485。它注明原 REWARD_RESULT 4313955 B / a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49 已由 Root 全文读取核验。原 H 为 1a2aece3f41-d253-2947d，request digest 25b9316ce03d11069478d15099af60174c4dc068f12f6a7ca260f9ec67b2dc02。

同一投影仍明确 outer owner RESULT collection=pending。因此这里不补造完整外层验收；Root 完成该收验并独立批准后才能运行实际 LP。先前 frozen 合同保留交付时“摘要待取”的历史状态，本文件记录后到的真实数据。

ACTUAL_CATALOG_INPUT.json 仅选择六组 result 的身份、moment160、四个 exact 期望、原 fee 与预算/未知字段；未做有理求值、舍入、排名或求解。原 fee.denominator 本来就是十进制字符串，完整保留。expectations 只去除未使用的 quality/net_reward 等冗余字段，原四个 ratio 的分子/分母字串逐字相同。原6组顺序固定 baseline P0/P1、mean P0/P1、full P0/P1，未删不利列。

ACTUAL_NUMERIC_PLAN.json 复制两原context的 index/identity/label 与 public/target/label/source pins，以及六个不同 law SHA。真实标签已由原 target 接合：1059 为0、205为2；这是离线验收身份，不是 root 选择输入。root 权重对两输入恒定，没有 label-dependent selector。

小输入 32605 B、数字计划1613 B，共34218 B。它们引用原完整投影/REWARD SHA。内核不会凭自己的 schema/hash字段重新证明大原件身份；完整读取与 source/H/target 认证由 Root 的已冻结上游流程承担。

## 数据域与计算

输入必须是两个 ASCII JSON 字符串，解析前总长度<=64KiB。verify 模式还将第三个 certificate JSON 计入同一输入帽。内核严格核顺序、五个共同来源SHA、每组law SHA、moment正域、eta/fee、mass denominator、已知路径预算、raw/normalized的精确映射及所有未知physical字段仍为null。

每次 solve 完成两套 11 行二维 LP，固定110个行对访问；每个有效交点核全部11行。dual 同样固定110个行对访问，若已找到证书则余访问不重复算det。输出全部访问状态，不掩盖 parallel/infeasible。候选 vertex 的 finite ordering 仅属于被冻结的数学算法，不是新模型候选选择。

integer_calls 精确定义为内核包装的 add/neg/mul/floor 运算及其组合调用数；parses、vertex_pairs、dual_pairs、row_checks另记。它不是所有 JavaScript VM 指令、内存读或CPU指令数。String/JSON/位长计算受固定输入、行数、bit/call与输出帽支配，但不伪装成免费实际墙钟。

所有 add/mul先核保守位界；分母为正。来自实际期望的投影前中间数预留8192bit，验证合法候选或证书也受同帽。输入未先约分也可；原长十六进制末尾零不删除。soft/Torch/旧3234表不参与运算。

每次核心输出<=1MiB；12例完整结果<=16MiB。12例实际调用为9次solve（其中3个准入拒绝）与3次verify（2拒1返）；6个完整synthetic solve产生12套LP。真实阶段另外只1次solve及1次fresh-worker verify。不存在新exp/log/模型/AD/随机票/外部LP。

失败保存工作账、当前phase及first_error；complete=false。已检查失败不当成“无可行提升”。原完整source-only草稿blob 9b51c52e270f72491cbcda5c360e90c46bd68d79 未执行且保留；最终内核另加完整law摘要header准入，最终fixture同步这三个字段。没有修改任何既有实验。

## 12固定例的资格范围

这12例是LP代数与接口反例，数字表不声称来自真实网络、完整leaf reward或物理执行；其source scope恒为synthetic。Q01的预定真值来自v<=u与u+v<=1，故u=v=1/2；Q02/Q03/Q05强制baseline；Q04保留interval unresolved及baseline精确ratio1；Q06检查负数floor/ceil；Q07 fresh verifier；Q08–12分别拒ID、MAC映射、未知费用填0、不可行primal、负dual。

它们不重跑原reward12、single-path16、capture18、旧30比较或六law fold，也不自动覆盖真实root RNG/dispatcher/decoder。Root只有在全部新12预期完成、来源闭合后才可接真实输入一次求解。

## Root 会话调用形状（这里未执行）

先完整 fetch 两源码并核pin，再由 Root 在现有纯JS会话装载函数。qualification 函数只接已核 makeCanonicalThreePolicyLP 工厂。通过后，实际 solve 消费两个小JSON的原文本；保留完整结果，再将 optimistic/conservative.certificate 组成 lower/upper 对象送独立fresh worker verify。不要将控制台预览小数反向作为输入。

源码没有物理发布、H或ref动作。精确有理权重即使通过也尚非可部署Q32票表。所有物理成本及全P/C边界沿主文保留，当前所有选权、gap、收益实际值为null。
