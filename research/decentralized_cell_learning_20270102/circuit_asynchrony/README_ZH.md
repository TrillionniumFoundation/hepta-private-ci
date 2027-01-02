# 有界异步 Cell Circuit 参考推导

本目录给出冻结图与共同 weighted contraction 下的异步界、删边误差和可用停止条件。它是精确有理数线性参考验算，不是模型训练、生产部署或收益结算。

原 actual_001 运行包含 32 场景、640 逐状态界、160 历史窗口界、32 新鲜残差、32 陈旧残差修正、32 删边以及 4 类反例。原始源码、RESULT.json、canonical trials gzip 逐字节保存在 CIRCUIT_ASYNCHRONY_EVIDENCE.json.gz 中。计数只代表这一轮参考运行。

独立审查补齐了受限状态域对 mixed stale inputs 的要求。当前 Python 参考仅删除一个未使用的 future annotations import，以符合仓库 AGENTS；原已执行源码保持原字节，没有追加运行或原生资格。CIRCUIT_SOURCE_ADAPTATION.json 区分两种源码身份，独立审查 JSON 记录适用条件和未闭合的生产接口。

H=B+D 是离散调度转换界，不是网络墙钟延迟保证。真实算子的 q、误差上界、工作域与版本一致性、调度公平性、成本和 owner 采用仍需独立证据。新增 typed Gaussian 工作不包含在此研究提交。
