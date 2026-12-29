# 静态调用、原帧与资源上界

这是源码静态上界，不是已执行的耗时/内存/归档资格。两臂各最多16 center、32 trial、4 FD endpoint、2 validation batch，因此最多108个48行batch：5184 forward，5184完整hard path metric，1536 NDU row reverse，1536 hard row gradient。两个context各108；108 batch.commit；32方向、64gate、8 FD report；96公开行；96 baseline行+2baseline context。合计最多 **14,062命名调用**，其中原设计13,954 primitive之外显式多计108次完整batch admission原返回，没有隐藏为免费调用。

每次调用一request一return；失败则用原exception替代return。另最多128个snapshot，所以最大28,252帧。成功HOLD会减少center/trial调用，不虚构执行到最大数。关闭时按实际分支重新核完整矩阵；每标签cap见 source/contract.py及 metadata/STATIC_BUDGET.json。

每forward完整21节点/576F64词，包含5 actor、20 refinement edge、20次64迭代三次逆。最大25,920 actor节点、103,680 refinement edge、6,635,520二分迭代；逆端点的附加F值也原字随forward返回，不伪称这些是额外记录API调用。hard梯度只用同一已保存21path表，最大1536行，2个softmax及5节点pullback每行。方向精确反平行门最多32×115个有理交叉比较，计在原方向primitive内，不新增候选或forward。

按每标签request/return的完整frame cap求和，再加128×256KiB snapshot和一个64KiB fatal exception备用，得到严格的编码准入上界 **222,953,472 B**。运行stream硬门256MiB，两者相差45,481,984 B。这个上界来自完整帧限额及调用数；任何实际返回超自身cap必须失败并保留前缀，不能靠摘要继续PASS。没有以预计压缩率掩盖最坏情况。

INDEX最多28,252个三元组，offset≤9位、length≤6位、SHA64字符，密集JSON不到3MiB，冻结门4MiB。每个完整metadata文件≤1MiB；完整源码payload≤4MiB。16个metadata槽、manifest额外1MiB、INDEX4MiB和原帧上界合计249,167,872 B，低于完整evidence门272MiB。实际archive成员最多128。ZIP_STORED上界按原成员总字节+每成员512+两次名字字节+65,536计算，archive门276MiB；逐成员完整CRC/SHA/EOF再核整档SHA。

顶层可下载archive/result/receipt及bootstrap原件总门280MiB。owned工作区同时保留展开evidence和ZIP，最低768MiB真实可用磁盘。一个Linux进程、固定一CPU affinity，RLIMIT_AS=768MiB；父cgroup建议至少1GiB。活跃数学图只保留一行；batch仅48个原梯度/metadata，读回只保留当前完整图及有限小索引，禁止加载全stream到内存。该结构与内存硬门不等于已经实测峰值。

Math wall为2,400秒；CPU soft/hard为2,600/3,000秒；总wall3,000秒，closing至多600秒且受总deadline限制。外层normal建议3,150秒，只给调度/状态收尾余量，不扩子进程期限。AS/CPU父hard门不足则科学前失败，不自动上调。math到期永久禁止新候选，closing硬退出不再执行文件finalizer。所有receipt与stdout也在同一个绝对deadline内。

旧实际约406秒主要是每次durable记录的wall时间，不是约6秒CPU训练量；本源码不按CPU数字虚构几秒完成，更不能沿用540秒/31MiB旧profile。以上新的显式界需要根选择真实可用资源后唯一执行，不表示现有Colab账户已准备或已分配。
