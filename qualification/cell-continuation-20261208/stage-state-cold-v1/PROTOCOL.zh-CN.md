# 已有来源的三冷进程状态迁移：执行前协议

本次仅复用 stateful-tool-loop-v2 已封存的14个完整公开观察及原 Artifact09。原 capsule SHA 为 3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88；原 archive SHA 为 9d9396249211f43a241eacab91981c88fd71a5e3517268a638bb78fafb69b01e；原 Artifact09 SHA 为 1a8f51349d7171ba23ef486eee302dadb4e74734c5505de6a83a549c21c05361。没有新的工具调用、模型forward、heldout或科学样本，原20/23/14实验不重跑。

执行器先完整核对以上原字节，保存本次输入、原 protocol、全部十二个 pipeline Python 源码、声明的 host runtime 和十文件公开 closure。使用 create-only 目录；必须在启动第一个 child 之前持久写入 PLAN。每个 child 只获得十文件公开代码副本及完整公开 stdin，没有 SQLite、owner原attempt/私有PLAN、未加盐环境承诺、mapping、未来任务标签或权限声明。runner可读取原archive以提取唯一指定 Artifact，archive与任何私有member不传child。这里不声称操作系统sandbox或native托管。

精确分配三个新进程，每个最多30秒、每个只启动一次，失败或UNKNOWN停止后续链且保留完整stdin/stdout/stderr/launch/PID/成本，禁止重用原请求重试：

1. migrate：原完整 Artifact09，原观察1..9，窗口5/6/7；预期9 sources、1窗口、4probe+1stage支持、24兼容映射。
2. continue：必须从第一进程产物持久文件重新读取完整 Artifact，原观察1..14，新增窗口10/11/12；预期14 sources、2窗口、4probe+2stage支持、24兼容映射。
3. restore：必须从第二进程产物持久文件重新读取完整 Artifact，完全相同的14 sources和2窗口；预期Artifact和SHA与第二进程逐字节相同。

窗口只表达已核对公开 read/stage/read 的条件关系，原托管/意图证明仍由独立 owner/native typed gate负责，child中的descriptor不能自行授予资格。此执行是已发生观察的状态迁移，第一阶段已知有更晚历史来源不等于原任务时在线获知未来；不声称重新验证旧任务行为。

实际求值应包括 prior验证与新状态推导：分别2/2/1次 checkpoint 重算，整数函数求值104/152/80，总336；公开来源拷贝9+14+14=37，prior来源拷贝9+9+14=32。这两个拷贝数不是独立标签数。stage支持从1到2，已识别token一直4，映射信息不增加。结果不能以“多事实”替代学习收益。

记录每child完整CPU/wall，保留child内部部分计时；总CPU为root完整进程到报告记账点加OS回收的三个child完整CPU，不再加内部subtotal。root最后报告序列化/写入被明确排除；另可保留外层整段进程计时。全阶段 native_authority=false、qualified_risk=null、NO_ADOPTION；没有 fresh observation、goal label 或 native Memory/Artifact采用。相同状态更新与来源向强 ordinary adaptive 开放。

唯一机制判据是完整来源与窗口不丢失、实际跨进程消费前代产物、精确派生/恢复和成本可追溯。任何门失败均报告原失败，不换样本、删曝光或把首个成功重跑包装为同次执行。
