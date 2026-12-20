# Promise事件桥：缓存与序列化实际进展

## 八上下文adapter复用

源f4fe50a010c796739e22e12b41097df772e9715b / f43a6ee3ddc401b8b4ec5a20f591c96139d4219d在原35CPU秒预算下唯一执行8f2dc6→83184→490989，exit2。17件3552485B全收，实际namespace核验通过，科学菜单仍为UNKNOWN_PARTIAL。

一次数据准备、3个完整catalogue、44个replay返回、5588事件、5个bulk、4个adapter后像检查完成。CPU35.007776313、wall35.249343287秒；第4个catalogue进入后触及预算。5bulk共3350516B，解压原字21230698B。

阶段CPU：catalogue serialization7.254629060、bulk publication8.789845842、column replay7.421611051、dataset preparation4.367638353。下一最小改动按完整key缓存catalogue编码，并采用相同ASCII JSON的one-shot；原gzip1/mtime0、单成员CRC、完整解压原字相等、fsync及读回全部保留。

## 序列化改版的实际负记录

源fb380d14d9fbf92f4045f87c506521a40811d141 / c1842a6aa47b61d03f1e9844023b4b50406f6932唯一执行54fc1f→81264→905b4e，exit2。15件2171639B全收，CPU35.006960633、wall36.817918836秒，RSS209328KiB。

2catalogue、38replay返回、4826事件完成；第39replay进入未返回。只有完整出版的一批22列／2794事件纳入3个bulk，另16个函数返回不能冒充已保存完整制品。

3bulk出版CPU1.261310261秒。其他阶段本次更慢，例如dataset8.428948603、38回放12.369064206秒；两次不是受控性能对照，不能据此声称总体加速或退化。原完整菜单仍未全部完成。

35秒是各旧尝试固定的本地工作预算。依据实际阶段账，另备一个80CPU秒／90墙钟秒有界完成配置，单独固定新源码和请求身份，保留旧失败；保持D/R原100秒内部门，不替换验证函数，继续同一4catalogue／88replay／11176事件菜单。文件、内存与服务端权限不扩大，不把延长时长本身计作研究成果。

## 范围与旧计数澄清

此桥使用已实际生成的22列原图，回放physical quality promise与三种递归目标；本轮未重新调用真实T模型。随机源条件均匀独立、真实费用、未知率下完整递归值及生产采用尚未建立。

此前prepared-dataset版43replay返回／5461事件中，只有22列／2794事件完整bulk落盘；其余返回计数不等于完整制品。旧source、partial、原终态与各次预算全部保留。

