# 同一首达核的已登记数值 v5 执行源

该目录保留可重建的完整 parent 源归档和独立审查。`PARENT_SOURCE_V5.tar.xz` 只含源码、旧 provenance、协议与 manifest，不含模型权重或输入数据。解包后须使用 `NUMERICAL_SOURCE_MANIFEST.json` 核对精确成员集合与每文件 SHA256；旧 151 manifest 是来源记录，不是修改后执行清单。

本次没有重新发明 event-time reset，也没有把旧 interval-end 语义改成连续事件过程。v5 仅对一个已定义的小概率区域恢复补概率及 survivor log mass：原直接 `S` 舍入为 1、同时 `2^-54 < F <= 2^-53` 时，使用 `S=1-F` 与 `log1p(-F)`。其余 Gaussian、bridge、reset、score、transport 与拒绝条件沿用原实现。完整 diff、严格原坐标区间与重新计算结果均保留。

新资格在原失败向量检查 31 个旧域坐标的 434 个前向量与 372 个一阶偏导逐位相同，并检查原失败坐标和显式 hit/reset 分支。原单坐标证书不能推广成新增整个区域的统一浮点误差证明。超出已支持数值域时仍应保留原 seed 与失败前缀，不重新抽样。

`cv-qualification-v5-b388/` 和 `cv-training-v5-b388/` 分别绑定这个 parent manifest。旧 `cv-qualification-b388/` 的真实 v2 结果及未执行的旧训练协议保持独立身份。
