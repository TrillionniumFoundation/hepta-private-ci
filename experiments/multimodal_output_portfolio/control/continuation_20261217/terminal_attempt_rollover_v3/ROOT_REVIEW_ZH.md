# ROOT：V3 attempt生命周期代码应用审阅

固定候选最初基线为3c00c8d63d0bfe1f110ba32570d3d20d2eac9628。ROOT在实际应用父提交be456d9cdef0b96e3eaf74186ad04a779a609183重取8个已有路径和4个新路径：8个完整前像Git SHA相同、4个为正常404。
12件Rust最终原件与独审包224bab61fd1525a4aa950efc177161d3e0f53fb4一致；36处唯一替换逐项正反恢复全文，没有依靠浮动main拼接。
ROOT全文读store223行、lifecycle155行、management37行、settlement163行、observed117行、bootstrap64行、两个新增测试132+103行，及合同/完整delta/独立peer。
另读runtime175–430、protocol130–390、training tests1–405，所有其它改变均由精确差分核对；未把这些范围说成ROOT又全文阅读全部12件。
原FileAnchorWitnessStore 269行完整复核：4096条上限、112字节头与记录、真实独占锁和持久CAS；V3的527条与原合同兼容。witness.current是已打开owner的缓存状态，不宣称新的外部盘面证明。

## 生效语义

默认fresh Unix配置创建V3，原路径保留由header区分版本；原显式附件不改。
V3最多16段×16个ID=256个attempt，512 start/final与15条boundary=527条。1MiB JSON frame、16MiB journal不变，实际字节可提前耗尽。
START保留final空间；roll还保留boundary与下一完整start/final空间，全局sequence和旧ID不重置。旧V1/V2的8/16容量与只读恢复保持。
重开V3保持held；显式当前checkpoint、完整见证链、无pending、实际重读journal成功才resume。旧只读附件和V1/V2不会被提升。
管理沿原execute、最终admission、management收口、旧settlement、send次序；最终失败保存原Error与历史并将V3held。旧已见证boundary查询不重新拟合、不追加、不恢复写状态。
partial I/O、未见证final/boundary或pending不会自动修补。retained_bytes是内部跟踪长度，不在partial I/O后冒称新的物理测量；unknown费用不补0。
checkpoint不提供授权，原owner/数据/签名/fit/publish/Memory grant未扩大。

## 必要工程验证

新增七个实际文件状态回归和一个原签名native全链回归，均尚未执行。
native新增四次真实observed fit以验证14→16→roll17→held恢复→显式resume18；它不是18个新实验，也不是自然任务效果。
必须保留已推fc46工程门的15个必要叶（包括Prompt），再加本8叶共23个必要叶，并运行完整原crate；原合同“上一门14叶”指3c候选历史，不能漏掉后续Prompt叶。
当前已排队50406283311只覆盖fc46，不能用于V3源码验收。新源码需绑定自己的完整工程门。
本轮纯文字/JSON检查118项，加普通Mac完整身份/输出接收2项，共120项全部通过。这些不是编译和测试。

## 原件

普通Mac H job 1a28b63dfbb-774e-6759，输入289866字节、24条源码/文档/前像字符串，完整stdout10388字节，成功0、stderr0、输出完整且持久化。
24项bytes/SHA256/GitSHA1全部匹配，ROOT另将normal read bytes_hex还原并核text、offset/size/eof。执行内容仅ROOT的15行纯数据哈希器，无候选AST/import/运行、无网络请求。
原H响应保原文本；没有经JS重序列化大整数。源文件用Git原件，离线executor没有被描述为可用。
旧V1/V2历史迁移、无限归档/长期全ID查询、完整训练成本与自然任务NDU收益仍需继续解决。本增量只实现有界保史生命周期。
