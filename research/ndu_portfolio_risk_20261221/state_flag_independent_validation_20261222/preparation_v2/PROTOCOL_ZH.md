# MNIST 官方测试集的一次固定准备

仅消费已验证的两份官方test gzip，共1,653,419 B；全部10,000行、原序、id=2000000…2009999。原适配器7780B/d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091保持原字节，几何、噪声、mask与seed完全沿既有发布协议。
先前适配器资格真实任务1a2a25f7117-d253-120a2已19例31检查通过；本入口消费其完整RESULT及根从真实终态导出的公开退出投影。该投影不是新的原H回包；原request/start/terminal/read保留在资格任务私有transport目录。
固定计划绑定wrapper、适配器、已测量432文件的runtime、两个gzip和资格记录的实际字节身份。新准备开始前及返回后逐件重读；使用CPython3.14.4、NumPy2.3.5，-I -S -B及新空pycache前缀。选定文件表不扩大为整个OS/动态链接闭包证明。
H直接持有唯一Python进程，120s/512MiB/CPU100%/nice10、BLAS线程1；不下载、安装、载入模型或训练。下载是已完成的独立两个固定GET任务，不在本入口中重试。
prepared_v1严格保存inputs.npz、targets.npz、RESULT.json、MANIFEST.json四文件，供后继评测消费。sigma仅记录完整数组身份，向量不另写入真实转换产物。准备身份、完整首错及末检另保存在独立evidence目录。
只有prepared完整四件、source/runtime/input首末一致、完整manifest及原H真正exit0/双EOF/完整durable终态共同成立，才允许后继目标盲导出；内部complete不能覆盖外层超时或失败。原失败与partial均保留，不换key自动再做数据准备。
本阶段0模型forward、0训练更新。MNIST是固定新域，不声称与旧UCI数据同分布或在整个研究历史从未被见过；后继固定编辑量不根据本域重新选择。

## V2：实际运行时的共享硬链接

原V1只完成暂存与元数据观察，未调用prepare、未生成真实数组。原H暂存1a2a2688f80-d253-1219a实际0，发现432个选定文件中421个nlink=1、10个nlink=5、1个nlink=10。V1入口额外要求所有运行时文件单链接，与已有合格安装不相容。
V2保留lstat普通文件、精确size/SHA与首末身份核对，允许已固定内容的普通硬链接文件，并把nlink加入读前后稳定性字段；symlink仍被拒绝。原V1源码/计划/元数据保留，不把这次静态发现写成科学失败或已做过一次数据转换。几何、噪声、目标、模型和数据选择均未改。
