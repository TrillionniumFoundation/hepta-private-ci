# 有限计数与外层资源边界

本库没有执行能力声明；以下是源码上界和供 root 接线的帽，不是运行结果或完成时间保证。

四个固定 split cap 为 2048、128、512、128，总和 2816。对一个上限 S 的 case，point/root≤5+2S，cell≤1+2S，prune≤1+S，全部 trace 行≤9+7S。四例合计 point/root≤5652、cell≤5636、trace≤19748。六个诊断另有6行，其中三个 effective-factor 案例各构造一次 Q96 根；另三例不构根。因此本轮 producer 全 root 构造上界为5655。它不是无限输入通用固定成本。

Reader 的计划入口为4次正例 verify、1次诊断集 verify、1次 cap-zero verify，再执行18次 case negative 和2次 diagnostic negative。Producer 还执行8次无根的 input-negative qualification。这个表统计这些登记的直接入口，未把内部 helper/Fraction 运算误称为同数调用。变异建立只对完整保存对象作复制/替换，不生成新的分配点。

数学输入每个有理数最多64位；输出有理数最多8192位，reader 字符串上限5000。单条 point 的有理字段数最多66，header 派生 model 少于128，cell少于32；原始输入受固定严格 schema 和标签长度限制。以128个5000字节有理字符串、64KiB原始输入和128KiB键/结构裕量计，一条完整 record 不超过836608字节。单个 negative 保存两条完整原/替换 record、一次原始 input 和同样128KiB结构裕量，仍小于3MiB。实际 owner 必须在写前执行3MiB单项帽，不能仅依赖这项纸面规划。20份请求应逐文件保留，不聚成一个超过正式4MiB文件门的工作文件。

总输出并不由上述较小单行帽自动保证落入原30MiB producer/2MiB reader工作额度。所有记录保留、非退款 byte/name reservation、实际3MiB流分片、关闭预算及最大逻辑 ZIP 仍是原有限 owner 的职责。碰帽即保存已写完整前缀并失败，不删除字段、不截断记录、不伪造 COMPLETE 或完整 HOLD。Root 新接线必须把诊断、20个请求和结果纳入原64-name/各角色 byte 账户；若不能满足，应在执行前另立明确资源合同，不能静默扩容。

建议沿原 owner 总480s工作+60s关闭/540s绝对，两角色各180+30/210s、AS1GiB、单CPU/nice15、FSIZE4MiB。其实际源启动时间、stream保存与进程管理必须由后继 owner 接回；本数学库不能证明它们。两角色210s不包括 Popen/模块启动/轮询，不能据此保证总工作阶段必有60s富余。真实 hard absolute 不续时。

时间复杂度为有理算术操作而非 bit complexity。原 skeleton 的字典和 live cell 扫描没有被宣称为最优堆算法。完整 Fraction 图的驻内存量没有从原成功尺寸外推；AS触发时按失败前缀处理。
