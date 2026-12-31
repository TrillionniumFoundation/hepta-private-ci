# Time-uniform u64 源包 V2：R1 最小修订

V1 完整38件原文 packet、原交付清单与 General 的 BLOCKED 原审阅逐字保留在 history/v1 和 reviews/v1；没有重标签成通过，没有执行过旧候选。

R1 由 ROOT 首先发现并由 General 独立确认：d2/k1/r1/n4 给 e2/m4/f12/ell4、A700/B288、z3<Q²4；平方搜索向上舍入为 a2，结果2/2合法，但 Kind::Statistical 并不代表半径严格小于1。覆盖公式和生产算法都没有因此失效。

本版只做以下改动：

- 方法说明把 Statistical 限定为 z<Q² 的搜索分支，明确允许 numerator==denominator。
- 在原 small_epochs_and_radius_bit_zero_are_explicit 测试内部补一次上述固定调用，核对完整 epoch、kind、半径与1步搜索。仍为8个测试函数。
- 手算锚、协议、计划和作者范围同步为23次新半径+4次原预算=27调用，16次合法半径返回、7拒绝，10次Statistical、121搜索步。
- 延续原每次调用通用157的保守口径，生产调用操作上界更新为3624；测试断言、u128独立核对、编译与实际费用仍不包含。
- 重生精确差分与版本元数据，不修改生产core、LIBRARY_EXPORTS或任何原fixed-n/basis文件。

当前文件名中的 V1 是原兼容文件/格式名称；执行目标必须按本包 SOURCE_FREEZE_V2 与完整身份绑定，不能只看文件名。三份新的控制元数据使用 V2 名称。

纸面单例与元数据读回不算编译/测试。本版仍为SOURCE_ONLY，等待独立delta审阅和ROOT最终source/RUN门。0 AST、0候选、0数值、0模型、0编译、0测试、0 ref变更；原资源提案与其他科学合同保持。

