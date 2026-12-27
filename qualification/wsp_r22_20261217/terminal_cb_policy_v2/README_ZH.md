# CB v2：看过拓扑后的明确资源修订

**当前是已完成构造资格、待 root 单次派发的准备包。** 真实 v1 在 rog job 1a283312a4b-774e-1235 成功退出，返回 TOPOLOGY_CAP；策略枚举为零，不是无可行策略。原 v1 源和原件均保留。

v1 已封印：19 个连通分量、64 个活动类、128 个正占用出现位置、26 个固定根。iid_06 有9类，iid_11有10类，超过当时每分量8类的资源上限。全部局部三元组为81,447，根检查上界为162,894，仍在原100,000/500,000总上限内。

## 只改变什么

PROTOCOL_V1.json 保留原协议字节。PROTOCOL.json 明确说明这是看过已暴露开发集拓扑后的资源修订：

- 每分量最大类数由8改为10；
- 使用独立v2输出目录和请求身份；
- 原共同CB候选族、两完整law、原64根风险门、四组主值、严格收益条件、总100,000三元组及500,000根检查上限全部不变；
- v1没有任何策略结果，因此不是看过候选收益后改门。

policy_core.py 与 retained_io.py **逐字等于已发布v1**，其完整源身份由 PARENT_SOURCE_LOCK.json/PARENT_QUALIFICATION.json 绑定。

## 避免重复读取的真实执行链

新增 resume_ir.py 从原 stdout 已绑定的 COMPLETE.json 开始，核验 manifest、RESULTS、完整 admission、64个根IR、活动类hidden48、统计和拓扑。COMPLETE 的917字节/SHA为 9ca7b8fc6d378992c7ded0437f2ef4d624a0d4341ddf85095e96f129254fb780；MANIFEST为14129字节/00c9920817527f8a9d64913f828841763aac3133c717e4212c28fecf8784167d。

导入后并非只信反序列化结果：每个正占用出现位置的原动作、概率、posterior、charge和存储reward重新聚合；全部class atom/mass、存储主值、原baseline law和风险均须精确相等。所有根记录还须完整canonical roundtrip，重新得到的LCM统计和图结构须等于v1。这里的hidden仅来自旧缓存字，不运行网络。

搜索阶段不再读202,684,069字节的原302角色。若得到严格正见证，才重读未修改的原302 admission，要求新重构IR与hidden同v1完全相同，再以原evaluate_T6_root验证全部64根及原summarize_primary。导入IR故意不伪装为完整inactive类清单；它不能直接替代这一步原输入验证。

仍保留全部局部风险可行选项。全局master的完整、仅局部argmax组合、上界与未解决状态沿用v1已资格算法。任何超限/失败均不变成不可行或最优。正策略也始终不是已实现的权重或生产准入。

## 新构造资格

20组实际PASS，640次原完整law评价器对照，全部为构造输入；约1.3718秒，真实科研input roles读取0、模型/训练/新DP调用0。新增检查包括：

- 仅允许8→10修订，拒绝改科学门或总预算；
- 9/10类预算边界接受、11类拒绝，均未进行真实策略搜索；
- 64根IR完整往返及所有局部选项/master相等；
- 篡改存储主值、posterior的F64身份、prefix、动作类型、成员关系、hidden字或canonical rational均拒绝；
- 超过961位的构造非dyadic系数以整数十进制保持，不转F64；精确原IR路径/SHA完整保存。

QUALIFICATION_ATTEMPT_1.json 是真实首次通过原件，QUALIFICATION.json 是逐字副本。父数学与v1核心资格仍保留，没有运行旧SCAN或native suite。

## Native后续的有限公共fixture

同一次导入产生 NATIVE_AGGREGATE_FIXTURE.json：最大位长的全64目标系数（包含常数）、两个IID组中最大位长系数（包含常数）、64根baseline Pnegative/CVaR。数值只用十进制 numerator/denominator，附原IR路径和SHA。选择仅按整数位长及固定tie顺序，不按策略质量；不包含hidden、输入feature或权重，也不声称执行了native计算。

真实v1的全目标系数已出现3609位分母，因此不能称原961-bit标量比较入口覆盖整个问题。fixture记录是否落入128×31=3968位单整数域；这只是未来入口域信息，不是native资格或NDU求解已经实现。

## 原件与执行边界

prior_v1/中五件原件已独立按stdout/manifest SHA核验。共享本地拷贝曾各多一个尾LF；这里只移除该一个LF且要求完整原SHA命中后保存，没有改任何语义或远端文件。

源码准备期间发生过一次共享磁盘ENOSPC，产生空的临时core拷贝；空间恢复后按已发布v1 SHA恢复。未发生真实数据读取或求解，v1原件未受影响。

真实任务由root读取SOURCE_LOCK、完整manifest后预发布并用新固定v2 key单次派发；不得对unknown作业另起key。沿用1GiB cgroup、CPU1核、原Python及650秒科学上限；所有写入只在独立v2 evidence。原始IR/hidden/joint-policy详细law留私有，公共fixture仅为已授权的聚合有理数。

