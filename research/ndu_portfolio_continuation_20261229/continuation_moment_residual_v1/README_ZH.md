# MomentBox 与 continuation 残差核心

本包保存 General 的冻结核心、完整基础副本和 ROOT 28 项独立实现审阅。ROOT 全文读取七个新运行模块、三个继承 P256 模块及 theory/API/qualification-design 文档；35 个冻结文件、15 个 AST、21 个依据和 56 个导入关联在原身份记录中保留。**这是源码通过，尚无本核心的实际数值资格。**

## 实现范围

`science_repo/continuation_moment_ndu_v1/` 定义严格类型的 Fraction 矩输入、可行域、矩风险包络、费用区间、有限树绑定与单侧残差递推。原有向外区间算术保存在 `science_repo/finite_census_interval_v2/`，未替换其数值参数或循环门。

不等叶深直接使用各自终端区间。给定策略必须覆盖全部节点；自动策略是逐动作 critic 下界的首个最大者，名称和范围按原源码保留。正残差使用全部原动作，负残差沿同一完整所选策略，不能将不同策略的下界拼接。摘要 hash 只检查内部一致性，不认证实际矩、后继支持或真实费用。

所有动作的矩、费用、策略项和目标身份在首个 P256 backup 前验证。拒绝尝试与完成工作分开计数；超时持续传播，普通失败保留阶段和运算差量，不返回部分根、策略或 gap。实际自然总体覆盖及完整主机费用仍未知，输出权限为 `DENY_ALL`。

## 冻结与审阅

原 `SOURCE_FREEZE_V1.json`、`SOURCE_LOCATIONS_V1.json`、candidate、全部 basis、作者冻结工具和静态读回逐字保留。`reviews/root/` 保存独立实现报告、身份读回及其原辅助脚本。ROOT 是此前矩定理的作者，这份实现审阅不被记作对自己定理的第二份独立证明。

`QUALIFICATION_DESIGN_SOURCE_ONLY_V1_ZH.md` 的 16+16 是未执行设计；本出版不运行该设计、不导入候选。当前还没有置信半径或缺失观测数据流实现，没有 full-HCSN、自然质量或全状态校准结论。

## 六包出版定位

本次同批发布 encoder reduction、条件校准 V2、连续残差策略、HCSN 费用/reset 敏感性、矩校准定理及本核心。`PUBLICATION_MANIFEST_V1.json` 列全部逐字原件、Git blob、提交分组和新路径前置条件；`SIX_PACKAGE_REFERENCE_MAP_V1.json` 将各主 freeze 的原路径映射到保存的出版副本。每个逻辑提交少于 500 个手写源码/文档行，历史和继承源码也计入相应分组；机械身份清单另行标明。

原 pending 字段、V1 条件校准错误和修订、旧实验负结果、未知费用及旧 metric UNKNOWN 状态保持。出版仅执行原件复制、身份/凭证扫描、仓库格式检查和普通 FF 提交，不新增科学运行。
