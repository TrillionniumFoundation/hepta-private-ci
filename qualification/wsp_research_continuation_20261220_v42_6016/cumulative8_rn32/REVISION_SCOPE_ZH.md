# 本版静态差异范围

- 六个数学与数据解码 helper：逐字复用 R1。
- freeze_native_endpoint.py：仅两处保存的 ordinal 26 → 215，逆替换应逐字还原。
- native_endpoint_worker.py：新独立 key、唯一末点来源字符串、禁止新原生模块导入；绑定返回 seed 全状态；初始化 SHA 由 q0 || q0 || zeroλ 改为 q0 || seed-x || seed-λ；结果保留两层执行身份及分列上游成本。训练、舍入、原门和所有预算不变。
- endpoint_binding.py：显式重建 v2，不冒称丢失草稿的原 SHA。只核 24 件来源、历史/重复/失败三种执行身份、首轮原件、189 链元数据、379 记录承诺与最终字节。零科学调用。
- scientific_entry.py：仅新 key 与最终协议 SHA。
- run_once.py：仅 envelope SHA、新 key 和上游真实终态 preflight 形状；启动、CPU/AS/wall、原两流及 Popen.wait/RUSAGE_CHILDREN 计量算法保持。
- 独立新 execution root，原 R1 与两个累计执行所有原件不改。

本次不调用上述科学模块，仅对源做 AST/字节审计，完整入口须 root 独立准入。
