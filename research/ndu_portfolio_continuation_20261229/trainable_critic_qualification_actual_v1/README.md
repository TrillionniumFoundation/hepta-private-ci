# 有限可训练 critic 导数：Trainable42 实际资格

**实际结论：PASS_FINITE_TRAINABLE_CRITIC_ACTUAL_WITH_SCOPE。** 原科学仅运行一次，32 次候选调用和 10 次独立参考调用均已有完整原始记录。本次发布从既有归档恢复字节，没有重新运行候选、参考、求导、模型或训练。

## 结果与适用范围

10 个成功候选与 22 个预定拒绝均按冻结案例完成。十个正例的六个聚合有理字段共 60 项、19 个分支的四个值与方向字段共 76 项，与原独立参考记录精确相等；分支质量和概率方向也与原参考多项式的对应系数一致。

P02 是仅改变 critic 的方向见证：原均值为 −2，二阶矩为 4，方差为 0；相应方向为 1/2、−2、0。质量方向部分为 0，critic 显式方向非零。这个固定有限例子验证公式中包含 critic 方向，没有给出真实任务质量收益。

原候选累计 12,205 次 Work 尝试，独立参考累计 10,970 个算术步骤。两种计数采用不同逻辑合同，不折算为物理费用。R21 在第 2,101 次尝试触发 WORK_LIMIT，已完成 1 个分支；R22 在预先到期的期限下于第 1 次尝试拒绝，未完成分支。R22 的覆盖范围限于预先到期。

详细逐例字段、限定和身份见 [独立实际报告](independent_actual_review/INDEPENDENT_ACTUAL_REVIEW_V2.json) 与 [原中文读报](independent_actual_review/READOUT_ZH.md)。原 [QUALIFICATION.json](evidence/originals/actual/science/QUALIFICATION.json) 保持 72,161 B 和 SHA256 `302c087e60d838e28fbe83c7f426a6bdeee852b5aa0cb2ce20ae756905d09c6e`。

## 封存、环境与生命周期

候选先封存 97 个成员，封存件自身为第 98 件；随后才导入独立参考。参考封存有 31 个成员，最终科学目录为 134 件。原模块快照仅新增独立参考模块，共同模块身份不变。

原 Python 为 3.12.3，单 CPU affinity 为 [0]，逐进程 AS 为 536,870,912 B。原科学 exit 0，运输回执记录完整进程树静止、清理完成和 ECHILD 路径。安全生命周期记录为一次 execute、一次 submit、一次本任务正常 release，正式状态 COLLECTED。

aggregate cgroup memory 的证明仍为 false，字节值仍为 null。物理校准、完整 host 费用、验证的 Fraction 原语成本和 native 等价费用均保持未知。不同层级时间继续按各自测量范围记录。

## 公开原件

[evidence/originals](evidence/originals) 保存 211 份正式 ZIP 原成员：134 件科学结果所在的 actual 目录共 139 件，另有 49 件科学源码及元数据、14 件运输源、6 件先决原件和 3 件 bundle 元数据。211 件共 2,702,720 B，恢复时与原 ZIP 成员逐字一致。

两个原 ZIP 继续保存在 Library。第二个是预声明的 22 B 空 ZIP。安全交付和日志保存在 [retained_public/actual](retained_public/actual)；控制 nonce、账号和原 provider 控制对象留在私有归档。旧运输容量失败及 V2 修订完整保留。

冻结源码、元数据中的 SOURCE_ONLY 和 NOT_EXECUTED 标签反映当时写入状态；实际执行事实由其后新增的原回执表达。独立目录中的依据快照不覆盖当前仓库的正式实现。

## 审计历史及当前访问缺口

原独立审计 V1 有 5,914 项检查，其中唯一 false 是把字符串排序的 ZIP 名与 Path 对象排序比较；完整文件集合实际相同。原 V1 exit 1 保留为历史事实。V2 仅修正该排序比较，另做 230 项 ordering-only 补充，未重跑完整审计或科学。

本次已精确恢复独立报告、读报和 manifest 三件。manifest 所列 **14 份审计过程附件目前仍为 ACCESS_GAP**，包括 V1 原报告、两版审计源码和 ordering-only 结果；其原路径、字节数和 SHA 均列在 [ACCESS_GAP_V1.json](independent_actual_review/ACCESS_GAP_V1.json)。旧独立报告中“完整保留”的表述描述当时状态，不能据此认为本次出版已经取回这些附件。

这些缺件没有被摘要重建，也没有被重跑替代。后续恢复只能追加原始字节。当前出版具备完整 211 科学原件与已恢复的最终独立审阅，但全流程附件访问缺口尚未闭合。

## 后续科学边界

本资格覆盖固定有限联合概率与可训练 critic 的导数关系。自然模型校准、真实训练质量、策略最优性，以及 HCSN 到自然控制的完整接线均未由本包闭合。

全部公开文件、重复原件的映射和私有保留范围见 [PUBLICATION_MANIFEST_V1.json](PUBLICATION_MANIFEST_V1.json)。
