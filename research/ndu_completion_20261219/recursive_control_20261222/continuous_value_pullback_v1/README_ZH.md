# Production graph continuous-value credit — source-only candidate

固定父：`d6473aee54ef87f1ec191b66015b4e4e5a70b857`，仓库 TrillionniumFoundation/hepta-private-ci。

## 已完成交付

本包保存八件完整候选源、四件修改前源（位于 review_source/）、完整统一补丁与补丁重建工具、26 件本次全文读取的原生产源、已有审计原文，以及新的审计、证明、资源计划和静态检查。新增两个生产模块与两个 sibling 测试模块，七项测试均未执行。四处既有文件只增加 module/export/test 注册。

核心入口是同一 EpisodeRiccatiGraphV1 的 continuous_value_pullback。它从私有成功 primal 读取 exact counts、mean/exp 包围和完整 continuation，输出固定严格策略连续模型的 terminal-net、conditional-probability、logE cotangent 包围。共享 child 累加全部 incoming；读取/分配/运算沿原私有账户计费。不存在新 utility、P 搜索、Encoder backward 冒充或参数采用路径。

## 阅读顺序

1. AUDIT_ZH.md：真实 forward/fit/求值/更新接口与缺失 VJP。
2. PROOF_ZH.md：目标函数、坐标、严格策略、边界、整数外包围和同账户前件。
3. SOURCE_FREEZE.json 与 candidate/：完整八件候选源。
4. SOURCE_DELTA.patch 与 review_source/：准确原父和可逆重建。
5. QUALIFICATION_PLAN.json：明确未绑定、不可派发的后续正常门与原帽。
6. STATIC_CHECKS.json：仅 source/pin/patch joins，不替代编译或运行。

实际状态为 null：0 H、0 Rust 编译、0 formatter、0 reference/scientific entry、0 模型下载或训练、0 ordinary ref 写入。七项回归没有提前填入结果。

原主仓共享 Encoder 只有 forward encode；离散经验 law 没有参数 Jacobian/score，BSDE 回归 Z 的增量坐标不等于权重梯度。本增量只补 canonical finite graph 到连续坐标 credit，真实 Encoder/state-model VJP、非光滑边界、参数采用与真实费用/时延仍未闭合。

## 接合规则

此候选不改另一个 agent 正在运行的 52 源、cohort branch-cost V2 或任何旧 checkout/target。最终共享注册文件如已有并行改动，由 Root 对确切新父只重放本包薄差分。新增生产文件各小于 500 行；源码暂分为两个可审阅逻辑提交（161 和 488 个新增行，未含正常格式化后的潜在展开）。Root 全文审阅及资源批准后，另冻结一次新的正常测试链。

原始 metadata hash 调用类型错误及纠正随包保留；原源码字节和任何实际执行都未受其影响。同行记录仅是给定公式的纯符号窄核，不冒称完整候选源独立审查。

## Root 独立审查

Root 已全文阅读新数学、审计、2 个生产模块、2 个测试模块和4处注册增量；109项独立静态检查通过，其中11件当前生产父源与实际已发布 capture 原字一致。七项测试仍未运行。

原完整 source bundle 分成 `SOURCE_BUNDLE.part000` 等 UTF-8 原字片段，仅为满足单工件上限；按 `SOURCE_BUNDLE.parts.json` 指定顺序无分隔拼接后核整体 617683 B/SHA256，再解析 JSON。不能逐片重新序列化。
