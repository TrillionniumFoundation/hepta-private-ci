# 源码独立审阅与交付口径

## 新代码

五件运行文件已逐件 immutable create_blob，并全文 fetch_blob 相等：
- AUDIT_QVI_SAVED_V1.py：14338 B / 238ff1c33c5988d7465abf6d752648df80436a3d3e5394ce8b751fb28a6f0d9f
- qvi_saved_io.py：7400 B / 8be0d2d10f8f8d2d825d97920d6c8f5ac9d1fd626e1bd77e85d5aec062239b6e
- qvi_saved_words.py：11496 B / 643328704b21511dab627e3224683b1cbd79714fac38222befc0f4f7ec909348
- qvi_saved_receipts.py：12245 B / d0fcfd0318330d42b1c077e22155e2c3b0c7c1d406d9722c245b32b9be8f0710
- BINDINGS.json：13886 B / 31a8c6bb9849e774596baa378d65b1f83035241341321fd327b696223f7e0fed

SOURCE_FREEZE.json 为 1257 B / 7a05c7601fe1746945f63ded93be810eebaaf86cbe81fb4d7df9015538c313e9。入口强制由 Root 通过完整 SHA 绑定该 freeze，再核五件运行源；被核原字节直接 compile/exec 三个纯保存审计 helper，不依赖 pyc 或第二次未审读。

本次全文审阅了原 qualification driver、完整 word 编码器、FullZ0V1、owner control/storage/checks/child 的实际代码。原全部 32 source 通过完整 pin 接合，不将此前 pin 验证扩成未读文件的新增语义覆盖。

## 关键正确性接合

1. 字节布局来自独立的 struct.iter_unpack("<Q")，不是调用原 Rust/Python writer。所有长度、tag 顺序、cursor/ticks/attempts/finalN/cacheN/traceN 都逐项核。
2. 原 direct words 计数、额外绑定、额外跨路径和额外 trace 关系分别累计，不能通过重复同一个比较把缺少的时间证据补满。
3. 每个 retained inspection 的 trace prefix 与原 reference trace 对齐；当前完整 400-word state 与相应 reference step state 对齐；finish 对 state、events、diagnostics、trace 的传递单独核。
4. 原 early owner snapshot 与 final owner 不混淆。原 disk RESULT 也不覆盖后续 FINAL/stdout 的可能失败。异常对象、首错、后错、close 清理错保留。
5. 输入先读后记真实完整 pin 与 metadata；finally 对已登记输入逐件再读。失败不更改原件。归档只读内存 ZIP，不产生或执行其中 ELF。
6. 私有结果可能包含 mismatch 原词，必须留私有；公开 source-only 包不含原模型、输入、native word arrays 或 H nonce。

## 已发生的静态检查

STATIC_REVIEW.py 已作为独立标准库元数据脚本执行一次：25/25，0 failure；四件 Python AST 通过，五件文件首末身份一致。仅执行 AST、hash、源尺寸和从固定菜单公式得到的整数账目；没有 import 审计模块、没有读实际科学数组、没有执行审计入口或原候选。

STATIC_REVIEW_RESULT.json：8941 B / c21d627c1e16e13c85e5f654f8d8bf6f98c7d9a5395427bf5a2b5d2a08cb0bd5。原静态执行 stdout/exit 另保留。它不证明 actual 保存关系已经通过。

## 留给 Root 的下一步

Root 已报告原 Colab 原请求执行/collect/release 成功。该事实与本包 SOURCE_ONLY 分开。待完整 11 原 artifact 和 Root 固定的 actual manifest 到位，Root 全文审核后可授权一次有限保存审计；新审计会原样保留所有不一致，不自动修正、重跑或补缺。

此包不需要新的模型前置、Rust build、NDU/root/FD，也不需要重派原 Colab 请求。对外部 provider 生命周期，审计只绑定完整原回执，语义解释仍由 Root 在相应正常合同内独立完成。
