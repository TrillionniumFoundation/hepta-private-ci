# Stage D：基于实际 C 资格输入的生产 V3 Writer

本次原生输入只在实际 C 最终源码上增加四处共 12 行 module/exports hook、两个新 Rust 模块和本说明。原 C 的完整最终树为 `65af794fa946ac569aba6afea3c052c12d2bb3a8`；其 final 回执 SHA-256 为 `ee380d3ea960aee8cefe6b2f3cf214cfd2ffda6db12dfaa4d7abb7b14f7523fb`，Ledger 151 项和 relation 8 项 gate 均有实际通过证据，final 字节等于 passing 输入且 final fix/fmt 后未重测。

D 本身尚未取得原生资格。新 writer 和八个测试来自原冻结 D 六源包，完整包 SHA-256 `3a23a21a37b0f76786e66d700bfdb5ebfaa23757ce2d952683ff1ace87d067b6`。两个新模块的未格式化 SHA-256 分别是 `b9daa65555c6448ee1dff8dd3624d18296a2ba53be04ff5f156ece8b65f897f0` 和 `f543eba8ca04d9870688fd315aa4081c772e085378e01cdcf735e68a766cc1c0`。四份旧 D 文件没有覆盖 C 最终源码；按唯一 anchor 加入窄 hook 后，移除新增内容会逐字恢复原 C。

原生门禁由 root 分阶段唯一启动。初始 scoped fix/fmt 后审阅并冻结真实 ready 输入，再跑 159 项 Ledger 与 8 项 decision_replay_binding relation；保留真实 nextest ignored/filtered 摘要。最后再次 scoped fix/fmt 并核字节与 passing 输入相等，随后不重跑测试。全部新格式、修复和失败都需要新的实际证据，不能继承 C 或草稿的测试结论。

本片的独立 V3 签名域绑定完整 Decision、原预约祖先/input context、三个输出承诺、后置提交头与当前 trust distribution/generation；真实 Generator verifier 和原 LedgerWriter/core/witness 完成验签与追加。只读历史对原 request/evidence/头与完整事件精确核对，过期或撤销后的历史不变成新执行许可。UNKNOWN 只允许观察、恢复原唯一提交，不代表 worker 可以重跑。

该 writer 不构造 sealed worker completion，不证明物理 worker 执行，也不启用新的 Agentd profile。实际 F RunStart、E capture、B reservation 的一次性合取、当前 owner/deadline 和实际 worker 返回值仍由后续 G 接入。训练许可、模型采用、留出增益、公开 PoUW 与 foundation model 能力不在此次资格范围内。
