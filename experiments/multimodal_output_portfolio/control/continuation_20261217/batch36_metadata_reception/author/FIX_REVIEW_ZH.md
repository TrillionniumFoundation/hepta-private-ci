# B36 最小功能修复静态审阅

## 共同前提

两份 postimage 来自固定 main 9b849 的完整已读源，原件以 Git blob 固定，并未覆盖。静态 patch 只改变两条普通错误入口，合计 1 行替换、1 行新增；无依赖、权限、资源、资格、阈值或公开数据布局变更。没有新增项目测试源码或执行边界案例。ROOT 仍须独立审核并决定实际原门。

## F36-01：概率质量有限性

原文件 tools/hcsn/identified_content_r13_20261101/native/core.rs，原 blob 76a39ffd78be92601b9a48af7c375d30133046e4，6,173 B。完整 context 的 compensated_sum 在 25–34 行，probability_mass 在 36–44 行。

postimage 4ac8c43df4ce462f649b429b93201f317b80f71e，6,194 B，SHA256 d09ad5db138ffde2cfcf5b8490370a73c1999353216d0b7d3550cf90bd013793。唯一差异是在原 mass tolerance 条件前加入 !mass.is_finite()。

理由是元素域与聚合值域是不同条件。对正常有限、归一化输入，原计算与返回值完全相同；原负值/非有限元素仍走 Domain；无法形成有效概率质量的聚合走既有 Normalization。不重归一化，不改 tolerance，不提出特定异常数据生成流程，也不从静态问题断言任何历史结果错误。

消费者为原 core propagation、prepared apply 和 C ABI 数值入口；当前 CLI 遇 Err 退出且未到最终 checkpoint 发布，不把本修复说成改变整个进程的事务边界。

正常回归要求：原有效 probability/mass/propagation 输出保持，原 Domain 与 Normalization 分类保持；新增有限聚合后置条件由原数值单元入口核验。这里不预填具体现有测试名、运行结果或独立科学证书。

## F36-02：空记录的受控错误

原文件 tools/hcsn/learned_native_r19_20261102/main.rs，原 blob 0fd880b8e0f5e6f1a891c5131e32a77643a0d129，2,497 B。完整入口先打开模型和 create_new 输出，再逐行解析 WORLD/QUERY。

postimage 1c8bb3b4185e6f6036f313fcbfb64c0724906670，2,550 B，SHA256 87635ac79dbbd5351cf843ad5827aa4bd48443d2b94e6d90ba54621823d3364b。仅在 split_whitespace 后增加 ensure(!p.is_empty(), "empty tape record")?。

正常 WORLD/QUERY 的 token、模型调用与输出逻辑逐字保持。空白记录明确返回错误；不选择静默忽略，也不删除已经写出的正常前缀输出。空文件无记录的原行为不变。错误经既有 Result/main 通道报告，不放宽任何模型维度或概率/间隙条件。

正常回归要求：固定合法小 tape 在原/新入口产生相同输出；普通空白记录通过正常错误返回且不 panic；空文件与已有输出 create_new 的原语义保持。本包不新增运行，不把回归设计写成通过。

## 构建与外部适用性

固定树显示两个目标目录没有 Cargo.toml；原 Research driver/构建脚本可能位于其他目录。B36 不编造 cargo/just target，也不借单个 rustc 成功代替原项目门。根 AGENTS 已固定，具体原门由 ROOT 根据相应 driver/构建声明绑定；本包 GATE_PLAN 列出条件。

不修改 shader/native numerical 参数、不迁移 checkpoint schema、不放宽 owner/generation、UNKNOWN、校准或能力 gate。两个修复与 B35 的 provider cache findings 是独立事项，不能把其中任一项静态 postimage 当全仓 blocker 已闭合。
