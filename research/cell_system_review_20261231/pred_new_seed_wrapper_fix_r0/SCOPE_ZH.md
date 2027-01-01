# 新种子任务外层协议复制校验修复

原冻结driver调用 `canonical(protocol)+LF` 保存各族的PROTOCOL.json；原outer却将它与含缩进的输入PROTOCOL_R1.json逐字比较。两份对象虽相同，保存字节按原设计就不同。新种子原科学child exit0，原provider/outer exit1；这个失败必须保留。

`protocol_copy.py` 给出未来validator的精确修复：首先验证原输入SHA256和长度，再严格解析并按照冻结driver的原序列化规则重建期望字节，逐字比较保存副本。它拒绝重复键、非有限值、原输入身份变化，以及仅仅JSON对象相等却不符合冻结输出格式的副本。

实际运行5项格式回归汇总检查通过，包含真实冻结协议和多种负例。此检查没有运行任何actor、随机数或provider，没有修改原ZIP或把原失败改写为成功。完整原科学数据是否可用于有限诊断，仍由对原状态、原输入、计数、环境与原分族结果的独立保存件核验决定。

本目录是新validator参考与回归，不是对已冻结/已执行OUTER_R1.py的原地修改。未来如采用，需要更新自己的source binding；旧任务不会因本修复自动获得outer成功资格。
