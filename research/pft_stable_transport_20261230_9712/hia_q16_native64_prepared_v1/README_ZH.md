# Q16 HIA 原生有限样本：执行准备 V1

已找到返回契约明确支持的 normal direct 路径，使用原42-op Q16 Core、固定64字面词、core_admission + encoding_check及一次evaluate。完整协议见 EXECUTION_PROTOCOL_V1_ZH.md；实际请求链见 REQUEST_SEQUENCE_V1.json。

本包尚未提交任何 artifact/context/candidate/verify/emit/evaluate；H只读25调用已保全。未修改任何profile/checker/科学源码。scalar-call独立证明不支持checked shift的事实保留。baseline/candidate使用同一代码和同一原生artifact，只观察正确性与可达性，不报告优化收益。

Root负责原身份单次派发、终态和发布；没有commit/ref改变。固定64词经另一代理独立手算；该手算不是程序资格。source-only原包tree0658e45f9a23b24effab35a5f506d012453b2e40的7件保持原字节。
