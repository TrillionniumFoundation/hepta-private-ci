# Count Core v9 面板：独立限定静审

固定 materializer 为 dc4652b1a70a3eb566a9804a775a18caffcc7e89（10844B，SHA256 4da1af87b9ac57e8ead31d8287f265962b523d615b5bc36147193b4743723c34），输入胶囊为 d972c188c74cc288bfe1d770a0b722b567918fcd，源核为 52dc8f809d41212661585834121233205d527056，计步记录为 e383f64b2bbe032bcf787468d3689406d7b6a5fe。

全文读取 materializer 与相关核函数；原胶囊 SHA256 d8b06772203664aaf6139de22466b9b4112c2e6257f46d749f50e17b9bd00207 已核。八正例的 current/observation/expected 共24份保存字节均逐份 base64 解码、核长度和 SHA256，并核头、t 与原 active 值。没有执行 materializer、HIA parser/VM/native 或模型，没有重新生成或枚举参考轨迹。

## 结论

未发现固定八正例、十六拒绝例的字节构造或预期返回码阻断。

| 检查 | 源码对应 |
|---|---|
| magic | frame 0x31544350 / observation 0x31454350，分别等于核的 827605840 / 826622800。 |
| T64 | 用原 t63 expected 的完整独立帧作为 current；核先拒 current.t>63，return11 在移位、transition、写输出之前。 |
| 非活动槽 | 128+65×8=648 为 (z=0,f=1,c=0)，t=1 时必须零；改1触发 return11。 |
| 无符号高位 | offset136 原 (0,0,1) 确为1；2^63+1 可装入 u64，但超过该 plane 的 remaining=1，必须 return11。不能把它先当有符号负值。 |
| 缺质量 | 同槽改0，使 plane 剩余额度不为零；完整扫描后 return11。 |
| 历史/保留位 | byte32、active byte64=2、unused byte65=1 由 prefix 拒绝11；观察 reserved byte24 由 header 拒绝10。 |

三个错误 extent、current magic、current commit、观察 reserved 共六例预期 return10，其余十例 return11；全部分支先于 begin 的首个输出写入。这不覆盖 return15 或写后失败。

输出初始全部 A5，仅 commit 四字节预置1。负例必须比较完整初始输出字节（包括短一字节 extent），所以旧 marker=1 不能冒充成功。正例 expected 全帧直接复制独立参考，未由候选重算。三个参数快照静态合计3201789B，全部 expected 输出拼接1600511B。三个独立 roots 仍是实际 profile 的前提；相同字节不等于别名，本面板不资格化任意重叠指针。

## 计步与实际运行的区别

独立源文本计数为9函数、65块、423操作，与保存记录一致。给定公式在 t=0/1/63 的算术分别为537744/538106/1280618；后两者的二次式在允许区间递增，低于所列1290000保守界与10000000参考上限。

本审查没有重新官方解析 canonical 程序，也没有独立重建 runtime 的全部 tick 实现。静态步数不等于实际 VM 步数、CPU/墙钟、批量内存成本或 native 正确性。最终只改公式渲染的证明50c858ee9ca16f200bbf7492cd0516c17b4509e3未在本次重新全文读取；上述结论固定于已读源码与 JSON，不把后继通知当新的审查证据。

本面板不认证业务观察、真实连续历史、当前 owner 或采用权限。满足 plane 总数的伪造 joint 仍可能不是可达历史；实际运行必须继续结合原 success receipt、完整字节读回和宿主版本/当前性合同。
