# 格点停止头：原生115有限资格

固定模型为条件于二元隐状态的p=3/4、hazard=0观察，成本区间为[27/2564,9/332)。完整九态head直接由已证明的有理仿射费用场构造；不同成本表示不同objective，不是同目标收益改善。

## 实际执行

- 主进程102次owned：59次正常返回，15次码10、6次码11、14次码12、8次码13。
- 独立冷进程1次正常owned转移；合计103次owned。
- 两实例各6次build-native，原生总计115。
- 构建另有12次非原生Core VM，baseline/candidate每实例各3；不能合并到native，也不能写作所有reference为零。
- 冻结准备已有102次固定CPU参考用例；之后custody修订复制原始字节。此发布和独立审计不新增任何native、VM、参考、科学样本或GPU训练。

SOURCE_EVIDENCE.zip保存全部36个净化成员，包括完整五个head、102主输入及冷输入、原生HIA与两份实际image、完整实际返回buffer及去私有标识的回执、构建账目、源快照与派生映射。新模块源逐字节等于原冻结源；共享依赖只留在ZIP快照，不覆盖main当前文件。public协议不是原协议字节，原SHA保留。

## 独立复核

research/lattice_stopping_native_independent_review_20261231复核完整653原始文件、25冻结项、298artifact行、103条服务调用、206个返回buffer。43次拒绝保持整个mutable buffer，103个readonly buffer未改变；真实DB请求、完整lease、image、generation与调用回执一致。两进程正常结束并关闭owner。

冷资格证明在新进程及新服务中按同一数值契约完成冻结的状态5到6转移。该入口无状态；它不证明恢复了持久belief前沿或执行了外部设备动作。commit字段仅标志完整数值记录。此资格不等于完整ABI域的机器语义证明、自然任务成绩、生产Cell采用或RSI升级。

原v1预检序列化失败及修复留在完整原件；公开包保留其摘要和原SHA。涉及私有保管位置的prepare源未作为公开脚本复制；完整原件保留它与所有冻结输入。Library同步因本地传输不可用仍pending，不能标为完成。
