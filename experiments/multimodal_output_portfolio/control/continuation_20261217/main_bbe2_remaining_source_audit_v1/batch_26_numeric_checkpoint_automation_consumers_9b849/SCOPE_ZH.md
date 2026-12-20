# Batch26 范围与证据边界

本批固定在 main 9b849ab60cb26677831b3fcac409317093e9585e / tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。沿 Batch25 已冻结 NEXT_SCOPE_PLAN（cea60e0b1c3cc26ed2a66b0b3710d7a04ac25c20）完成恰好 50 个未覆盖原路径、597,992 字节、16,835 行。全部原源正常 Git 全文取得、按原 blob/字节/SHA 校验并逐段阅读全文。

正式前置是 ROOT 已接受的 fixed 1,243 / dd25 1,245，回执分别为 e414a5f34520e7f8700cd40f30e42d28ffc3c84c 与 7878c398ef3622fdaea97c879093e6e87fa9bade。本批 fixed 1,293 / dd25 1,295 仅为待 ROOT 复核的候选并集。原 selection 文档形成时的历史 pending 字样保留原字节，不用它覆盖后来的正式接受状态。

103 个可见完整段获得阅读信用。b26r076、b26r077 因显示截断均为零信用；前者由 b26r078 与 b26r079 覆盖，后者由 b26r082 完整补回。替代段允许超过被拒绝区间，但最终每个源文件的已接受区间连续且不重复。正文、源身份、段身份与并集由独立元数据脚本检查；脚本成功不生成语义阅读或项目测试成功的信用。

最终路径分类为 8 个 implementation_candidate、42 个 test_or_test_support_source。原 selection 的简单分类把 src/bin/test_final_use_issuer.rs 列为 implementation_candidate（9/41）；其源码明确是测试辅助程序，已接受的前置目录统计也把八个未读 Rust 路径全归测试类。因此本批只校正该路径的分类（8/42），保留原 selection 原字节和首次元数据失败记录，不改变 50 路径、blob 或阅读信用。另三个冻结模型/CSV 原数据作为 supplemental 依赖全文读取，保存在 SUPPLEMENTAL_INPUTS.json，合计 793 字节，不加入本批 50 路径或全仓覆盖计数。

允许的操作仅为静态文本阅读、既有源码正常 Git 获取、字节/行/集合元数据检查、不可变 blob 创建和完整回读。没有执行任何项目源码、Rust 测试、模型、encoder、训练、H/HIA、浏览器子进程、网络 provider 或攻击复现；没有 Git tree/commit/ref 更新。现有签名和摘要调用仅按既有接口绑定做普通功能阅读，没有密码分析目标。

语义范围包含数值 neuron 状态/投影、plasticity 候选、固定模型 qualification、inference 票据、objective/canonical 消费、TaskFlow 调度/恢复、Browser 子进程生命周期和明确封闭的 native gateway。报告不把 fixture 代码、未运行回归、静态模型标签或 run-start 记录写成新的大模型实验。
