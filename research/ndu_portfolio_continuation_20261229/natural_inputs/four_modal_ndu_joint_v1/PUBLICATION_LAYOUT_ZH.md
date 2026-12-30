# 公开归档布局与保留范围

本目录只整理已经完成的一次科学执行及只读复核，没有新增模型、原生求解或训练。

- README_ZH.md 是独立审阅后的结果说明，保留 TAIL=false、coverage=false、video=0。
- frozen_repo/ 保持 57 科学源的原 repository 相对层级；其 40 项历史依赖逐字对照父 freeze。科学与运输共 72 包内成员只复制一次。
- actual_rog_v1/ 保留全部非源码公开原件和两个安全 operator sidecar；原公共 ZIP 的 119 成员映射逐项列在 PUBLIC_ARTIFACT_MAP_V1.json。
- independent_review/ 保留原始只读核验源码、727 项一致性审阅和原数值审计结果。
- history/ 保留最初 inventory reader 错误和更正、发布清单尚未审阅时的原 inventory，以及早期 operator 摘要。
- 早期 ACTUAL_SUMMARY_V1.json 中若干 null 来自读取不存在的顶层字段。它不替代完整 QUALIFICATION.json 的 failed_setup 记录；未知失败工作 W/U 的 null 与实际零模型调用是不同字段。此历史摘要未被改写。
- transport_preparation/ 中原 source-only 标记、未提交的私有 manifest 和源位置保持原字节，不能被当作另一次云准入或实际执行。
- 原三份 ZIP、私有输入、权重、SQLite、Tensor 和原生 ELF 留在 ROG。RETAINED_ARTIFACT_IDENTITIES_V1.json 仅记录身份，不含这些载荷。

冻结原完整资格、原错误和不利结果均保留。此包不是四份输出或实际 TAIL 恢复的证明；完整 setup 对照属于独立后续阶段。
