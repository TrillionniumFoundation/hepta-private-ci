# V2 实际失败与后续最小修复

正常任务 `1a28e26f7f0-774e-87b9` 实际退出2，无超时、自动重试或取消。10项结构fixture通过；其后加载固定初始checkpoint与bank，在绑定元数据时抛出TypeError。`binding_facts={...},` 的末尾逗号使字典变成一元素元组，runner第268行使用字符串键失败。

失败发生于真实live tree构造前；本次没有76次live head、质量下限枚举或生成质量结论。ROOT完整收齐3原件，合2,654B，逐件SHA和长度匹配原manifest。stdout597B和stderr450B完整保留，后者是原模型requires_grad张量转标量警告。

发布前实际wall23.119854532182217秒，user CPU13.070064、system0.6247199999999999秒，峰值RSS329,928,704B。旧已耗费用与失败记录保留。

后续V3单独task仅删逗号、增加exact-dict形状门、更新执行schema及fresh路径/pins；原query、encoder bank、初始checkpoint、模型、exporter、floor核心及资源门均不变。历史V1同样有该源级错误但未执行，不能记作V1实际失败。独立审阅也在V3 peer中明确更正此前漏报。
