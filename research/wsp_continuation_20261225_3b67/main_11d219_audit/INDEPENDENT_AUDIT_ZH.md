# main 8f38 → 11d219：56 路径独立只读审计

## 结论与证据等级

本增量可作为研究材料按原 Git blob 合入，同时保留本报告的范围说明。没有发现足以推翻已公开的有限预算推导、同一运输对偶上界族结论、或已成功的 F32 补丁语义拒绝与恢复记录的公式或接线错误。新增一项应独立修补的保全缺口：`SEMANTIC_HEAD.py` 将每次 head 返回暂存于内存，直到整组 72 行完成才写完整原件；中途失败不能保证保留所有已返回的 logits。

已成功的两组 72 行回放仍然成立。本审计没有把该失败窗口追溯成成功结果无效，也没有把正常拒绝后的逆补丁恢复推广为任意崩溃、未知完成状态或所有生产恢复场景的证明。

本次完整读取 56 个变更文件：12 个 Python、28 个 JSON、16 个 Markdown，共 481,592 字节、9,712 行；全文覆盖所有新增 Python、证明、协议、报告及结果的控制字段。全部原字与 Git blob 身份一致。另只用标准库做 AST 解析、严格 JSON 解析和身份交叉检查，没有导入研究模块，没有运行模型、Torch、LP、DP、原生程序、encoder、训练或旧资格。长整数在部分审读输出中仅为显示而缩写，保存的原字与哈希没有改变。

证据分为两层：本次直接核实了这 56 个 Git 文件及其代码逻辑；F32 私有母档的 574 payload 完整核验是该增量中已保留的独立审计结果，本次审读其完整核验器和公开 RESULT，未再次打开或解码那个私有母档。不能写成本次重新核验了全部私有数组。

## 1. 固定身份与覆盖

- 仓库：`TrillionniumFoundation/hepta-private-ci`。
- 基线：`8f38e21f94aad4998029ab62bdd93347d897daac`。
- 目标：`11d2197b359893bd3294b83feee5c4ff7626490e`。
- 目标整树：`4cb89106897125165ec5f221061ddf38d3ffa3b0`。
- 目标研究子树：`8ad7081a7ea0ca0d317e9fd6173d819ac0332a71`。
- 三个提交依次为 `60c2ce59d3b17d626c819ec957f645d88ed1121f`、`601f8455b7b2ef5cd7770ab64997ee5d929b6672`、上述目标。compare 的 ahead=3、behind=0、merge-base=基线。
- 55 新文件和 1 个 README 修改；Git tree 中这 56 个对象均为 `100644/blob`。没有生产模块或工作流修改。

| 目录或文件 | 文件数 | 实际审读重点 |
| --- | ---: | --- |
| README.zh.md | 1 | 相对基线的增量与结论范围 |
| act_full256_price_bound | 9 | PRICE 约束投影、原 256 坐标恒等式、预算必要界 |
| act_full256_unprotected_bound | 8 | 去除 PRICE 后的必要界、旧证据独立坐标复核 |
| f32_semantic_rollback | 14 | 原生返回载荷、Torch 真 head、拒绝/逆补丁/租约生命周期 |
| f32_semantic_independent_audit | 8 | 母档、分页、SQL、原件与 gate 的独立核验器 |
| secondary_eta_partial | 9 | 固定对偶变换、67 点原件、超时与资源异常 |
| transport_dual_family | 6 | 固定上界族不能收紧 P 的严格代数结论 |
| pocket4_status | 1 | 历史只读快照与资源门口径 |

`METADATA_READBACK.json` 记录每文件的 Git blob、SHA-256、字节数与行数。12 个 Python 仅做 AST 解析，28 个 JSON 均拒绝重复键和非有限常量。64 个引用能直接绑定本增量内相同 SHA，带长度的引用也一致；另外 178 个指向旧源、私有原件或脱敏前版本，本次没有假定它们都是本增量文件，也没有将未重复取回等同于身份失败。

## 2. F32 补丁 → 真 Torch head → 语义拒绝 → 逆补丁

### 已完成的有限闭环

`RUN_LOOP.py` 先持久化请求与 intent，再发 owned 调用；从实际分页返回取得载荷，核完整布局和预期字节之后才认定 `known_stage`。逆补丁消费实际已确认 stage，而非重造期望候选。未知完成状态不会自动当成成功或自动发新调用；已知 stage 的异常路径只尝试一次恢复。相同键回放核对请求、返回和数据库身份。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/f32_semantic_rollback/RUN_LOOP.py)

公开原件显示：9,988 字节 adapter = 472 字节头 + 2,379 个 F32 字；固定负对照只改变 B 的两个字。stage 的 72 行 logits 都不同于原值，PRICE 32 行字节保持门失败，因此被拒绝。ACT raw 仍为 20/40，推荐均值仍为 0.5，coverage 门仍为 40；这不是质量改进。逆补丁恢复完整 adapter 原字，第二组 72 行 logits 和 v2 输出逐字回到基线，四个 gate 恢复。两次 owned 调用与同键重放分开记账，三份租约最终 released，active=0。[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/f32_semantic_rollback/RESULTS.zh.md)

native F32 在此是载荷编辑与逆编辑的特定历史 runtime 资格。Torch head 仍由实际 Torch 环境执行。该结果没有证明当前 MCP 整数后端能执行全浮点 head，没有证明 HIA 全 400 状态模型已原生执行，也没有生产 adopt。

q1 在 `jsonschema` 缺失时、首次 dispatch 前退出的事实仍保留。q2 使用相同 RUN_LOOP/SEMANTIC_HEAD 原字，只恢复已存在的私有依赖文件；没有以重算科学掩盖原失败。公开的 `.redacted` bootstrap、prepare 和协议与原执行版本分别登记，不能直接充当逐字可执行原协议。

### 新发现：每次返回到最终落盘之间的窗口

`SEMANTIC_HEAD.py` 第 240 行取得 `head(x)` 返回，第 242–249 行做 shape、finite、base-hook、zero-B 验证，第 250 行才追加内存列表；随后还有 v2 推理和其它检查。第 274 行形成汇总，第 280 行才写 `ACT2_LOGITS`。失败分支保留 traceback 和计数，不能恢复函数内尚未落盘的完整数组。[位置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/f32_semantic_rollback/SEMANTIC_HEAD.py#L240-L280)

若第 k 行的 head 已返回但验证失败，当前行可能尚未进入内存列表；前 k−1 行也未逐次持久化。若后续 v2 或末尾诊断失败，已返回的 logits 仍可能只在内存。本增量成功的 144 次返回已保存并被独立核验；本问题针对未覆盖的失败分支。

建议另起维护 revision：每次返回后、内容验证前，以固定序号保存原字和元数据，再验证和汇总。用固定虚拟 callback 失败夹具检验保全次序，不需重跑 144 个 head、改旧冻结源或改科学门。本次没有实施或执行该修补。

### 独立母档审计的范围

`f32_semantic_independent_audit/SOURCE.py` 核查安全 ZIP 成员、574 payload 身份、八页载荷还原、四个实际 native buffer、相同键回放、23 对 RPC、只读 SQLite 副本、请求/nonce/witness/费用与租约，以及保存 logits 的 gate 重算。公开 RESULT 为 PASS；没有新模型或 native 调用。[核验器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/f32_semantic_independent_audit/SOURCE.py) [原 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/f32_semantic_independent_audit/RESULT.json)

本次审读完整核验器及 RESULT，并核源/协议 SHA 与固定 Git 文件相符。没有把其原运行时间当成本次时间，也没有把 coordinator CPU 当成包含全部子进程的总 CPU。

## 3. Full256：表达能力与预算可达性分离

### PRICE 保持下的必要界

固定保存的 72×256 dyadic 特征，PRICE 32 行与 ACT 40 行分开。参考中心 r 的能量为
\[
F_r(v)=E_r+\tfrac12\|v-c_r\|^2,\qquad R_r^2=L^2N_r.
\]
保留 PRICE 响应后，先将中心投影到仿射可行集，得到 \(\bar c_r\)、固定底价 \(C_r\) 和投影 Gram \(M\)。对一行目标区间 \(I_i\)，闭区间最小必要能量为
\[
B_i=C_r+\frac{\operatorname{dist}(\bar g_i,I_i)^2}{2M_{ii}}.
\]
严格 ESC 上端点不属于可行域时，端点只是下确界，等预算也应拒绝；源码和证明处理了该区别。[证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/act_full256_price_bound/PROOF.zh.md)

实现用整数 Bareiss 消元、精确除法和 Fraction 验证原 256 坐标，没有只信任投影域残差。秩 72 的依据继承已冻结的独立秩证据；正对角线本身不构成满秩证明。单行必要界的最大值只是共同目标的必要界，不是联合最小范数解。

### 去掉 PRICE 仍不能进入原预算

去掉 PRICE 后，相同固定 head 类的单行界为
\[
B_i^{free}=E_r+
 \frac{\operatorname{dist}(b_i+h_i^\top c_r,I_i)^2}{2\|h_i\|^2}.
\]
原坐标复核比较它与旧 PRICE 保护界，保留 \(B_i^{protected}\ge B_i^{free}\)。公开结果中，原 raw 错误所需的最小 L 约在 45.86%–45.98%，v2 错误约在 27.66%–32.91%，原 L 为 binary64 的 0.005，其精确 Fraction 保持原字。两个参考中心和目标集均单列。[证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/act_full256_unprotected_bound/PROOF.zh.md) [原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/act_full256_unprotected_bound/RESULTS.zh.md)

能够排除的是：在该固定缓存、保存的 intercept、固定 B 与参数化、固定理想实数预算类中，以原 0.5% 半径修复任何原错误。256 维响应在无半径限制时满秩可达，与此不冲突。

不能推出所有 encoder、head、NDU 策略或一般神经网络都无法改善；也不能直接当作原始 F32 norm gate、未合并逐层浮点运算或任意后端的逐位不可能性证明。本增量没有运行新候选、QP、BP 或模型。

无 PRICE 源码已有 peer review 明确说明，逐行新界和比例原件在循环结束后集中写入，中途失败未必保存所有已完成的内存行。本次确认该已披露限制，不算新发现，也不否定已完成输出。

## 4. Secondary eta：保留真实部分失败

原固定计划为 192 点与 3 个区间，使用已保留对偶、完整 1,469 列与 free τ 条件，未启动新 LP。实际 durable 点证书仅 67 个（ordinal 0–66）；第 68 次列检查完成，却在随后 `min(after[:tau])` 的 Fraction 比较时触发共享超时处理器，尚未写出该点。没有区间证书，未达到原源码输入后检及完整上界结果写入。[失败核查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/secondary_eta_partial/Q1_FAILURE_READONLY_AUDIT.json)

原 source CPU 约 69.8245 秒、wrapper child CPU 约 69.9049 秒，超过请求 hard 65 秒。SIGXCPU 与 SIGALRM 共用处理器，没有保存 signum；终止子进程的实际 getrlimit 也未保存。原因仍不明。本次不以当前机器读数、Python 延迟信号的一般解释或外层未超时，替代缺失的原证据；不声称 OS hard limit 已严格生效。

后来的十输入只读核验能够证明当时读回原件身份相符，不能把未完成的原 source 后检追认为已执行。原进程仍为 exit 1 / completed false。

## 5. 同一 transport 上界族无须再扫一遍

对固定对偶变换族，
\[
U(t)=\min(P,B(t)).
\]
保存的第一个点 \(t=-1\) 已满足 \(B(-1)\ge P>0\)，所以 \(U(-1)=P\)；任意 t 又有 \(U(t)\le P\)。只要原域包含 −1，严格得到
\[
\max_tU(t)=P.
\]
它不依赖将后面的失败网格重跑完。P 保留原 Q64 区间
\([9692127817851866,9692127817851867]/2^{64}\)，不能替换为相邻十进制点。[证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/transport_dual_family/TRANSPORT_FAMILY_LIMIT_AND_ENVELOPE.zh.md)

分段仿射上包络、非负列的统一质量修补及 hinge 分段分析在同一固定证书族下成立。若换多个对偶取最小、换 η 依赖的另一上界、换有效切平面或策略类，需要重新处理交点与有效域。

“同一族最大上界为 P”不等于“真实策略最优收益为 P”。现有可行共同增益仍为 0，真实最优仍只保留在原 [0,P]。固定 (1,1) 的很小上界不能当作全 η 结果。此次关闭的是继续计算同一族能否收紧 P 的问题，没有关闭全局共同策略最优性。

## 6. Pocket4 为历史资源快照

15:06 纽约时间记录是三个文件的非原子只读快照：RUNNING=0、active prediction worker=0、quote=0。服务 active 与训练任务实际运行是不同状态。内存压力、窗口不足及当前 segment 的 socket 失败原样保留，未修改服务、权重或 broker。[原快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11d2197b359893bd3294b83feee5c4ff7626490e/research/wsp_continuation_20261225_3b67/pocket4_status/REFRESH_20261225_1506_NY.json)

该快照不是本次审计时刻的实时状态，不能由服务进程存在推断持续训练。本次没有重探该机器或绕过资源门。

## 7. 合并与后续边界

建议 root 以 `MERGE_PLAN.json` 的 56 个原 blob 合入研究分支。计划保留原 Git mode/type/blob 和 SHA，不重新生成科学文件。README 合并前仍须检查目标分支已有修改；有额外增量时做正常三方合并，不覆盖并发工作。root 独占 Git 操作，本审计没有创建或更新远端 ref。

明确仍开放：

1. F32 semantic 每次返回先保全再验证的异常路径维护；成功回放不需重跑。
2. 原 secondary eta 进程 CPU 约束异常原因；原证据不足就保留未知，不用新环境覆盖。
3. 固定 transport 族之外的新有效上界或真实可行增益；旧网格重复计算没有新证据价值。
4. 实际浮点后端、生产恢复、自然数据泛化与多模态 NDU 净收益；本增量没有这些闭合证明。
5. 固定 full256 head 预算结论对其它参数化/动力学的外推；需要另设合同与证据。

本报告、身份清单和引用只针对上述固定 head，未覆盖 main 后续变化，也没有执行新的科学调用。
