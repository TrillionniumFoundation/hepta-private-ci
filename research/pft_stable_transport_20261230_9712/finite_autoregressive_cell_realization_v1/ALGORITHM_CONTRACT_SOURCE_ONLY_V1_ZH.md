# 有限 token 轨迹的 Cell 实现合同（SOURCE_ONLY）

## 1. 合同层级

本合同是 FINITE_AUTOREGRESSIVE_CELL_REALIZATION_V1_ZH.md 的有限算法化说明，没有执行。它引用已证的单锚点 rank-one/投影步骤，不更新任何已冻结 V1/V2、native88、factor codec 或 HIA 模块。

最小直接路径只处理每个 Cell 一个去重 raw hidden。一般共享 key 多锚点系统可输入经独立核验的共同解见证，但不在直接路径中自动运行一个未冻结 solver。所有需要模型/数值的动作均须 Root 另行冻结源码、限额和来源后才执行。

## 2. 不可变输入与类型

一次任务具有一个不可变 generation，至少绑定以下字段：

- model/body/embedding/parent-head/bias/tokenizer 的完整来源与字节身份；untied 或 copy-on-write 证据；head shape、行序、温度单位。
- 完整 prompt token IDs、目标 continuation IDs（含最后 EOS）、合法停止规则、teacher prediction offsets、M=总 occurrence 数、预声明 M_max。
- cache/attention/position/batch/precision/kernel 语义，以及 teacher 与递归 hidden 的相同条件或误差合同。不能把 CPU/Python 版本相同当成 head kernel 已验证。
- d=128、v=50304、固定 J={0,2502,4797} 的直接实现分支；一般数学 J 属扩展合同。target 不在 J 时不得走“无条件 target 提升”。
- Q16 exact ties-even、F32 域门、非法回父、中心顺序、闭球边界、N_max=64、半径 cap 和真正 consumer 的版本。query 不读取正确 target 标签。
- 已知 finite F32 hidden 原字节及每行 SHA；完整父 logits 的 exact/interval/native 类型，不能混用；预声明 margin Γ、原验收门 1 和保持门（如适用）不随结果变化。
- 每字段长度/元素数/整数位长、算术 work、输出总量和模型 forward/positions 的有限上限。cap 失败不自动提高上限。

来源 pin 是身份，不是数值真值证明。完整父分数必须能追到相同 h、W0、β 与运算含义。若采用原生 logits 而没有实数误差界，不能把它们送入 exact 最优投影并标记成理想解。

## 3. 有限构造顺序

### A. 轨迹和状态准入

1. 先核全部长度、类型、身份和停止合同；M≤M_max。按正确前缀生成唯一 occurrence 表，不在运行时根据候选结果挑输入。
2. 若没有合法既有特征记录，计划一次有界 teacher 取得：第 (r,t) 行只使用 p_r 与 y_{r,<t}，核完整 prefix ID/offset。这是真实模型工作，不计成数学免费输入。
3. 处理零 hidden、非法 F32、target 不可编辑和相同前缀冲突。完全相同 raw hidden/score 规则而不同严格 target 可给出两个相反 margin 的不可行见证。
4. 对每条 hidden 精确量化一次。相同 raw hidden 且同 target 可合并；不同 raw hidden 的同 key 直接返回 KEY_GROUP_REQUIRES_COMMON_SOLUTION，不能标数学无解。同 key/同 target 也须这一门。
5. N≤64；大于上限停止。所有保护 key 与目标 key 冲突须按真实任务处理，不能把旧保护点从列表删除来通过。

### B. 支持与实数候选

6. 按固定整数规则建立 R_i；R0 合法性以实际版本为准。完整核所有 Cell 对严格分离，以及全部被承诺的保护 key 路由。保留中心/半径/顺序/代际身份。
7. 对每个非零锚点，读取完整竞争词表并形成 exact Γ-margin 问题。选定目标行提升或已证一维最小投影；不能事后在两种方案中择优而不记录。计算 δ_i 和 U_i=δ_i h_i^T/||h_i||²，保留 exact 见证。
8. 独立核 U_i h_i=δ_i、完整实数竞争门和所声称的范数恒等式。对于同 key 共同解扩展，要逐 occurrence 核完整 margin，不能只验中心。
9. 构造其他 head 行不变的绝对行 P+U_i。若 exact δ 不是可表示的 F64，不能静默使用现有544B factor编码；选择已声明的展开绝对行方式，或以 ENCODING_NOT_EXACT 拒绝。

### C. 存储与原生充分门

10. 对绝对行按固定 RNE32 一次舍入；所有词保持输出字节与 exact residual，overflow/位长/work 超限按失败保留。
11. 逐 occurrence 求存储对分数的精确残差，或者可核上界。外部误差合同提供 native 算术 ν 和如有的 hidden 差异界；先核路由稳定再核完整竞争门。
12. 每个竞争者须满足“理想 gap＋有符号存储 gap−执行界≥1”，或其保守绝对值版本。不得仅报告目标 logit 增量、三个编辑行内部比较，或忽略 outside 最大竞争词。
13. 任何门未建立时，保留候选/失败与来源，返回 NOT_ESTABLISHED。它不授权改目标、缩 margin、扫半径、重新采样或自动迭代到通过。

上述是显式有限步骤，不需要对主体 backward。它仍有数据读取、完整前向、竞争词扫描、路由几何、算术和写入费用。

## 4. 真实自回归消费顺序

以下是待实现 consumer 的算法合同，不是此次运行记录。

对每个请求清除/初始化规定 cache，固定 generation：
1. 对当前真实 token 前缀做一次 body 前向，取得真实最后 hidden。
2. 先完成全部128坐标域检查，再 exact Q16；用冻结 roster 唯一选择父或 Cell index。不得把 gold target、teacher 时间编号或正确前缀表作为路由输入。
3. 只读取得对应的完整 head/patch 视图；保证一次 forward 不被另一请求的 mutable 安装打断。若通过临时改 head 参数实现，需要串行/锁住安装—head—恢复，或等价的无共享写 functional 实现。
4. 按已绑定完整 50304×128 head 图计算全词表分数，应用规定解码。输出实际 argmax，写入真实前缀。不得用三个编辑行 GEMV 替换后仍继承旧 full-head native 证明。
5. 只在实际 EOS 或规定停止发生时结束。若 token 偏离目标，记录失败；后续真实错误前缀可以继续用于故障观测，但不得用正确 teacher hidden 冒充真实状态或补齐 EOS。
6. 恢复完整父参数和相应状态，核前后身份。原生接受必须包含目标、保护（若声明）、真实递归/结束语义与恢复，而不只是 teacher 成功。

数学定理允许对每个正确 prefix 用已验证的 ν/hidden 合同完成条件性证明。若选择真实递归有限验证，它需要新的明确预算和原始结果保全；未运行时 native_observed_pass 必须 false。

## 5. 产物与失败语义

至少保留：

- 每请求/步的正确 prefix 定义、teacher offset、target、source hidden 身份及 key；
- 去重与拒绝记录，N、roster 全部中心/半径、所有分离/保护见证；
- 每 Cell 的 exact δ、范数/可行见证、绝对 F32 patch 字节与编码身份；
- 每 occurrence 的完整竞争门，或与完整词表等价且有出处的 outside 上界；signed storage residual、native/hidden 误差条件及其证据身份；
- 所有 attempted/returned/validated 算术和 forward/positions、字节读写、完整失败与资源终态；不能把 gate 工作记成 body 加速；
- 如另行运行，实际每步 token/route/hidden/full logits、停止事件、父恢复与完整进程成本。

状态必须区分：

| 状态 | 含义 |
|---|---|
| INVALID_INPUT / SOURCE_MISMATCH | 类型、域或身份不满足 |
| EXACT_CONFLICT | 同状态相反 strict target 或已验证共同系统不可行见证 |
| KEY_GROUP_REQUIRES_COMMON_SOLUTION | 当前单锚点接口不覆盖；不宣称一般不可行 |
| ROSTER_LIMIT / RESOURCE_NOT_ESTABLISHED | 固定容量或计算上限拒绝，不声称数学无解 |
| ENCODING_NOT_EXACT / STORAGE_OVERFLOW | 目标无法按所选数值容器/有限F32合同编码 |
| REAL_MARGIN_VERIFIED | 精确实数锚点门成立；未自动覆盖存储或机器 |
| STORAGE_MARGIN_ESTABLISHED | 实际存储行的精确实数门成立 |
| NATIVE_CONDITIONAL_ESTABLISHED | 在明确 body/router/kernel/误差前提下可用轨迹定理 |
| NATIVE_OBSERVED_PASS | 仅另行获准的真实有限递归及所声明各门已完成时可填 |

总体泛化、历史参数识别、无限容量、未知输入保持、分布式采纳、Outcome 和生产 owner 发布不从以上任一数学/有限执行状态自动推出。

## 6. 数量与位宽预算的固定方式

先冻结 M_max、N≤64、k=3、d=128、v=50304；所有循环的上界直接来自它们。路由中心互距最多2016组、每组128坐标；保护距离另按已冻结 |P| 计。单锚点展开最多24576个F32词，绝不能按“每Cell1536B”漏掉 N 倍。

朴素 teacher 取得的前向上限是 M；其 position 总数是完整前缀长度之和。未来真实递归验证前向最多 M，早EOS/错误停止只减少实际完成数，不自动记为成功。若使用预存特征，只记录本轮真实读取，并保留历史取得身份/成本，不重复宣称新 forward。

仅完整 logits，单侧 raw 大小就是4Mv B；M=64时为12877824B，父/候选两侧为25755648B，尚未包括 hidden、源、事件、JSON和归档。任务须先证明全产物上界，不能为了满足上限丢负面完整分数后仍称全量保全。

精确有理运算的输入/返回位长、临时整数界、分母非零、每 primitive 计费、RNE范围和总输出 cap，须在真正实现前从具体源码证明；本合同不把维数有限当作任意 bit cap 下无条件成功。不得把现有544B F64 factor的长度保证迁移到非二进有理 δ，也不得将可变 roster 的 schema 通过当作旧固定12 HIA/native已经实现64个Cell。

## 7. 本次交付

本次仅源码阅读、符号证明和合同文本。原稿 e8913a…已完整审读；未读取该目录里的 actual JSON、真实输入或权重二进制。所有模型/数组/门/RNE/solver/资格/云进程执行数为0。公共 Git 仅创建未引用文档对象，Root负责独立审阅与发布。
