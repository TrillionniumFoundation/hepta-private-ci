# HCSN authored clock memory：原生有限资格

新 MCV1/MIV1/MSV1 内核完成 153 次 owned 调用：91 次正常更新全缓冲相等，62 次拒绝保留原始完整状态。五个固定组内，86 条后继调用实际使用上一条返回的状态字节。另有 6 次构建准入 native，native 总数为 159。

标准 HIA 构建准入还进行了 6 次非 native Core VM 解释执行，完整保留于 build/measurements.public.json，不能与 native 合并，也不能写成所有 reference 执行为零。未重新运行 CPU Memory.ingest 或独立列表参考，无自然任务样本、GPU 或生产模型采纳。

## 已验证的范围

S=2..33、C=1..8 的有限 ABI；本次为五个具体正常序列和 62 个拒例，不是整个参数域的穷举。i32 位表示、事件引用顺序、未用槽的规范零、u63 边界和连续时钟均纳入输入。完整 Gene/config/state 身份由 host 审核；内核只比较 opaque 标签，不认证外部事件。

最初 adapter 的 close 未 fence，被独立审查发现并以显式测试替身复现。原源码、13 项结果和复现保留；修后新增关闭前置拒绝测试，14 项机械检查通过。内核和原 153 个输入没有改变，旧 526/96 资格没有重标。

原生 entry 不实现 interpolation、resize、持久 Cell owner、任务效用或 theta 连续过程的充分性。运行时长含构建、进程、记录和持久 I/O，不是性能比较；同镜像 build baseline/candidate 的微小计时差不能算算法加速。

## 工件

NUMERICAL_EVIDENCE.zip 包含完整冻结运行源码快照、完整 Gene/输入/预期、所有实际返回缓冲、去私有命名空间后的回执、六 native 与六 Core VM 构建报告、机械与修复记录。PROVENANCE.json 逐项绑定原件 SHA 与删除字段。完整原始服务账本和工具元数据另保留，公开派生不把内容哈希当作执行授权。

复现应使用 ZIP 内 source_snapshot 的完整固定依赖；此发布没有回退公共主分支中的共享 CPU 文件。公开协议显式保留 original_protocol_sha256；其去私有路径的字节不冒充原始协议。
