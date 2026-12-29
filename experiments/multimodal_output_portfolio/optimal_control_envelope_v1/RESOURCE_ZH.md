# 预注册资源与完整性合同

状态：SOURCE_ONLY_UNRUN。参考入口0、模型forward/backward0、H0、Rust/测试0、普通ref0。只有两次本地 stdlib AST 解析：首次解析两份初稿，第二次只解析最终改变的REFERENCE.py。它们不import候选，也不调用run；原请求、原stdout、前一REFERENCE版本均随包保留。

## 固定范围

- 3个决策节点、每点2动作、3个终端、8个固定策略；没有外部输入、可变菜单或参数选择。
- theta检查点3个，tau检查点3个；总case上限17、检查记录上限1024。
- 固定求值调用上限：policy24、Bellman primal3、方向6、soft9。
- 每次进入逻辑算术/浮点函数，先登记attempt并核200000操作总帽及从initialize起30秒绝对deadline。首次被拒绝的request可令attempt记录到200001；该次不执行算术，不刷新deadline。
- 有理输入和保留结果的 numerator/denominator 各至多4096bit。由两个已限输入做单步add/sub/mul/div，归约前整数至多8193bit；这不把Fraction内部GCD步骤伪记为一个实际CPU周期。
- 对已计算但结果超bit帽的操作，保留computed=true和完整结果，再记录首错。完成计数只包含通过后验的操作。
- 每次标记的exp/log/float-flow也先计费并拒绝非有限结果。有限for循环中的float加乘/转换及普通Python结构动作未逐条计数；因此logical counter是明确的参考工作口径，不是完整物理CPU或内存账。
- 该计量不是EpisodeCounter，不能兑换或挪作生产200M/utility费。

## 时间、输出与失败

内部30秒在操作边界核验，不能硬中断正在运行的Python/C标准库调用。未来Root正式wrapper应固定外层不超过60秒、512MiB、CPU100%、完整stdout/stderr各至多4MiB，并以实际授权请求为准；本作者包不启动该wrapper。

JSON报告的验收cap为2097152B。若最终报告超过该cap，结果complete=false并保留全部有限前缀，不静默截断；它不是“超过cap仍视为成功”。外层传输必须完整保存双流，不能以尾部代替全报告。源中不存在无限重试、随机数、网络、模型加载、用户输入或可扩张数据表。

首次异常停止后续工作，原case/策略/节点/检查与last_operation都保留。snapshot失败分列cleanup_error；未完成case不补算缺失值。序列化不能据失败再运行数学入口。已消费入口或已初始化meter再次调用会拒绝，Root应保存原失败后另审明确后继，不重跑同版本。

## 正式执行前与执行后

执行前必须核两源、完整冻结参数、同一解释器命令、唯一intent和上限；此刻实际执行路径/解释器/时间均为null。执行后才可以写actual完整性、实际work/check/case数与耗时。语法通过不意味着参考数值通过，float1e-10检查也不是interval认证。

同包只读PROOF是10132B / 8b4f4f552dd9b04a0e2658f6b99ea5a42d0685f40e130e81761595bb19189938；原理论同行cc2e21320b1f8b3ee975b7928c8e8d3217064908及修订复核f9a2800e1f9f66fef6e4c45be7225d53a28a337b不包含本参考的实际执行。
