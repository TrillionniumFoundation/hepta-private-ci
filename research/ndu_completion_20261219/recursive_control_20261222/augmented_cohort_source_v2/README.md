# Augmented cohort source V2：待正常门的实现

日期：2026-12-22（America/New_York）。

完整源码及 28 项 authored 测试保存在 `SOURCE_ONLY_BUNDLE.json`，Root 对三份生产模块、两份测试文件和父接口进行了全文审阅，70 项字节、接口、patch 与注册检查通过。这里没有新增 Rust 测试执行结果。

实现保留同一份完整来源的 sample/evidence，按正完成时长生成 Done／StillPending 分组，并验证真实成员集合的互斥与覆盖。公开分组键不含 hidden outcome、private join、sample 或 evidence；完整来源摘要仍绑定这些原始字段。来源准入和后续全部年龄步骤共用原私有 episode counter，错误与 unwind 保留已付工作和部分前缀。

当前完整来源只接受已完成且声明公开的完成字段，Unknown、删失、缺失或隐藏字段会拒绝。所有来源保持 synthetic / DENY_ALL；公开声明尚需自然数据披露证据。branch-specific fee 已保存在各完成分支中，但生产 V2 估值、真实终端 assessor、物理服务、owner 生命周期和自然多模态收益仍待实现与验证。

Root 已批准准备独立 52 文件后继：待本批实际 postfmt 父源确定后，合入原 47 文件草稿和本包五个新文件，使用一个正常双 crate 测试流程。原 47 UNBOUND 未被覆盖。本目录属于源审阅交付，不能替代那次门的实际结果。
