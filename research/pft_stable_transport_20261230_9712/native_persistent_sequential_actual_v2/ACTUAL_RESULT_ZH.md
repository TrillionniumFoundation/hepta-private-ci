# 持久顺序原生 helper R2：唯一实机结果

状态：已保存88请求的持久顺序原生调用及完整原件保全通过。本轮没有模型前向、VM、构建、候选权重生成或自动重试。

## 实际完成

一次R2执行只启动一个helper并保持一个会话。88个请求均完整且及时写入，88个原生调用返回、88个回复通过原值与缓冲区检查；176份退出后query/body快照一致。父进程取得真实wait4 exit0，确认自有进程树为空、stdout/stderr双EOF、源/输入/运行时后验一致。最终accepted_queries=88、terminal_unknown=false、native_invocation_unknown=false。

原生对象仍是同一generation 2、6272字节body和原HIA ELF，运行时为固定CPython3.14.4。输入是已保存的88个query，包含此前得到的递归输入；在线模型未来hidden尚未在此轮产生。原native内部Q16解码/量化仍实际执行。

Root完整读取247509字节OWNER_RESULT.json，SHA256 fd72f9ac9f5f037db3594fbaea588b3093c709827e2463b65fcce5c47c996e13，并核外部exit0及完整持久日志。随后独立检查原件ZIP：361件原文件1151643字节全部CRC/SHA正确；360件owner inventory、176快照、3条原始流逐项对应。含打包清单共362成员，ZIP为728664字节，SHA256 bcb7f3b0f341de9da032bc301ad0f4c95143fb2422dadfcd8bf79869edb6bbda。私有原件不复制到公开目录。

## 实际成本与时间范围

| 量 | 观测 | 范围 |
|---|---:|---|
| 完整helper wait4 CPU | 0.183011秒 | user0.149475 + system0.033536 |
| helper峰值RSS | 42460 KiB | 单进程高水位 |
| owner自身CPU前缀 | 0.152963461秒 | 截止最终receipt序列化前 |
| owner墙钟前缀 | 3.369214747秒 | 含helper及此前保全，不含最终receipt写/fsync/stdout/退出 |
| 88次准备阶段合计 | 1.760868142秒 | 快照、pending、完整意图帧持久化 |
| 88次通信阶段合计 | 0.065436971秒 | 管道、解码与返回门 |
| 88次回复后保全合计 | 0.823595130秒 | 持久化、语义与readbuf验证 |
| 88次含保全查询合计 | 2.649900243秒 | 上述三个不重叠阶段 |
| 原native ctypes合计 | 0.002968073秒 | 通信阶段内部，不重复相加 |

通信单次最大3.463368毫秒，nearest-rank样本95%分位2.148478毫秒。含保全查询最大234.252678毫秒、样本95%分位172.234057毫秒。固定88条各一次观察不构成未来实时保证或统计服务等级。

此前single88/batch88整体arm费用与本轮单helper费用范围不同，不直接用其比值宣称端到端加速。完整owner最终写出/退出的独立CPU未产生，保持未测；模型推理/训练本轮零调用，不能填入路由加速比。

## 修复及失败谱系

R1首query实际写入前触发SEND_DEADLINE并接受0条；原失败和UNKNOWN标记保留。R2在持久准备之后启动一秒通信窗，写后、解码后、返回前均拒绝迟到；全部准备和后置保全仍受115秒总预算。新的局部时长不是原含持久化端到端窗口的同指标复测。

11件源码/协议全文回读、7个AST及14组字面时钟控制先通过，Root随后唯一派发实机。独立静态审阅另核585项字节及差异条件，没有代替实际运行。[源码与Root审阅](../native_persistent_sequential_helper_prepared_v2/ROOT_REVIEW_ZH.md)。

一次读取误用旧通用文件名得到FileNotFound，随后按源码读取正确OWNER_RESULT.json。归档落盘遇workspace ENOSPC，保留524288字节失败前缀后转有空间的home卷。两者属于原件读取/保全，不是新的科学执行。

## 接续实现

本轮external_Runtime_generation_lease_implemented=false、adoption=false。接下来把持久router接入真实weight worker与逐步产生的hidden，绑定同一body/参数generation和不可重放请求账本；helper最终wait4前的query ACK须与终态分开。新的联合运行仍需验证真实模型输出、76参数恢复及完整系统费用。

最新hepta-runtime默认分支837d0b1b78c1230b6953dcc6a35a738799961df7的weight_runtime仅12个模块，尚未包含通过Indexed152的PFT indexed provider。研究实现已验证与默认worker已合入是两个不同完成条件，正在推进后者。
