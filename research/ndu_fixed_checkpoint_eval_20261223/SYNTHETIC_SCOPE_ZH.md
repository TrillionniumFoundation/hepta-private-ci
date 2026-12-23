# 固定两 checkpoint 评估：标准库资格范围

状态：仅候选源码。20 项固定检查尚未执行；模型、真实 checkpoint 重建、真实 codec、实际 eval CLI、完整成功收件 gate 和独立 eval reader 均未被本套检查运行或判定通过。

正例共6项：常值有限律的手算 G=7/16、reward=9/32；对 min 先做逐叶运算的 3/8 与错误 min-after-mean 5/8 反例；合法但空文本的 completion=0/failure=1；负 CE 差与固定 ±2^-32 量化扩张；synthetic 六文件原生 ZIP_STORED 格式；35 件真正的源代码原字节闭包读取。最后一项只读取源码，不 import 其 ML 部分。

14 个拒绝反例覆盖质量总和、bool count、Q32、模态顺序、旧训练 mode、额外字段、8MiB 总量、名字顺序、bool file size、不符原 checkpoint、模拟已导入 ML、bool native exit、failed/0 矛盾和源文件改写。完整 case IDs/预期拒绝集合与地面真值均在 SYNTHETIC_PROTOCOL.json，不能在结果之后改变。

synthetic tree-shaped fixture 有76个payload和73个加权atoms；它只为单元算术提供有限律，不冒充原生成器产生的9节点树。真实整 checkpoint 的正向 byte-reconstruction 另由未执行的 packer 和未来 pre-ML admission 完成。本套原生 ZIP 格式例也不调用 provider、分配 runtime 或改 native 合同。

资格器必须由先验冻结的外控在精确、无额外文件的 source stage 中运行：完整 CANDIDATE_SOURCE_MANIFEST.json 和外部 SHA 在 sibling helper 导入之前逐项核；-I/-B，单 child120s，异常后最多一次10s回收；完整输出原件、每个失败 traceback、原始 stdout/stderr、真实外层 exit、source/input 前后 SHA 和完整归档保存。未经 root 具体 GO，不运行资格器。

原件保留包括所有 synthetic INPUT/OUTPUT/RESULT、tampered 35-file 源副本、完整候选和 runtime source copies、环境元数据原字节、QUALIFICATION、全部文件 manifest。实际输出上限32MiB/512件是保全门，超限或磁盘故障不得丢弃前缀或伪称完整成功；外控应保留真实失败状态。临时注入 sys.modules['torch'] 只是 guard 负例，finally 删除，未导入任何 ML 包。
