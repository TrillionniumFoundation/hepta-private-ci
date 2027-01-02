# Bank 薄入口导出器独立窄审 V1

状态：BLOCKED_SOURCE；R1、R2 必修。范围是 exporter 与原 Bank 返回结构/保留接口，不是原 425 科学的重新资格。0 Python、AST、import、fixture、模型、候选、reference、测试、provider、owner 操作或 Git ref 修改。

## R1：正常完整图的策略原字节逐件落盘必超文件帽

活动 exporter 17f71c69bd7387f25ae2c32e77892b9b8060de4d（13968 B，SHA256 93afc5576248111b3ed57eb0e250a56dbc42b5a69dc37d53c485196d6c01d2f6）的 project 在160–161行把每个 bytes 直接交给 Retainer.add；214–216行递归真实 NodeValue dataclass 的全部字段。活动 IO 44bff629601abb76f433ceca4ded37fd59dc6264 在175–177行预留24件，已有占用与新字节文件合计至多1000件，总合同仍1024。

完整 envelope b86b093cc3cc1605c09526b9ac645418ebc8b474 在49–51行要求2478个值。numeric ca02556a8231a76c04d820c29230179e589a0815 在103–107行逐节点保存 policy_raw；policy 2a31b71cbd453b63afecb37be6168b768e2da677 的13–23行编码中包含 node.index。因此2478份原 bytes 内容互异。IO的内容去重不能减少这个下界。即使把其余原件/owner占用都假设为零，2478仍超过1000；正常完整图导出必报 INCLUSIVE_RETAINED_PREFIX_CAP。这是静态结构反例，不依赖模型输出或执行时间。

完整 policy_raw 已嵌入原 point.numeric.bin。精确 writer 是：
basis/envelope_source_v1/basis/shared_weight_table_source_v1/science_repo/h36_weight_table_v1/compact.py
blob 444789360c51400e7a51636bfe9285a9004c1924，6518 B，134行。
其111–134行每节点写 value pair66B、terminal pair66B、selected1B、policy_version32B、policy_length2B、policy_raw、每action三个pair共198B。若该节点起点为o，则policy从o+167开始，下一节点为o+167+len(policy_raw)+198*len(actions)。63–108行先核轴/字段，完整文件≤4MiB，2478节点、至多10259动作。point_originals 2c76f2e6f56b33647402b6da8cb6fc53baf9d0d1 的56–68行也保留该布局。

最小修订可让投影引用已保存 numeric.bin 的精确范围，并核切片与当前原 bytes 完全相等。须同时覆盖 NodeValue.policy_raw 和 complete_policy 中重复出现的原 bytes；只特判前者仍可能在后者逐件落盘。不得删策略字节或增大1024帽。有限内联/聚合也需另证容量，但本审不替作者预先选择新格式。

## R2：compact_pending 的真实有效 bytearray 前缀会被静默遗漏

同一 compact writer 的48–60及113–134行保存 compact_pending，字段包括 expected_bytes、valid_bytes、buffer、raw、current。buffer是原 bytearray；put 在25–30行逐次更新 valid_bytes，raw只在完整编码末尾转成bytes。因此在中途编码失败时，buffer[:valid_bytes] 是已生成的原始证据。

export.project 只在160行处理 type(bytes)，没有 bytearray 分支。该对象落入217–223行 opaque 分支；label包含 compact_pending.buffer，既不含 pending_value、pending_original，也不含 pending_encoded，因此不会标 unrepresented_pending_value。有效原前缀可被省略，而新投影仅将它记为一般live/transient对象。这与保留原失败前缀的合同不一致。

修订应显式识别该真实pending格式，严格核0≤valid_bytes≤len(buffer)、expected_bytes及raw/游标状态，保存原有效前缀，记录总缓冲长度与有效长度。未写零区不能冒称已生成。若必要前缀无法保留，须有明确retention failure并保留先前已写原件；不能仅放入opaque清单。旧425 writer无需修改。

## 已核对的接口与有限接受

1. self.kept 持有被object-id去重的对象，已闭合临时字典id重用的旧风险。
2. 原Journal.rows/raw与pending、producer originals优先于整体投影保存；后续失败不删除已写前缀。
3. Retainer先记占用和complete=false，再create-only写原字节；成功才标complete。partial index可反映未完成写入。
4. 内容去重除length/SHA外还有实际bytes相等检查；声明SHA/bytes错误在保存原字节后报告。
5. Work的limit/deadline/started/units/attempted/calls/by_kind/library_observed/secondary均有明确投影；caller另留snapshot。export没有对Work check/take/reset/refund。
6. 原Work与保留阶段外层时钟分开；这不承诺任何失败后一定在墙钟内收取成功。
7. actual_results≤8对应四initialize、四readout。payload/emission优先用owner视图原字节；否则仅这些真实结果域进入原durable_bridge.encode，明确标为新保留序列化。
8. Registry/PrivateInputs/JointForward只读有限字段，不把模型/owner能力实例送入通用序列化器。
9. BankFamily/BankTableSession/EnvelopeEvidence/AttainedPathEvidence/CompositionEvidence以及Grid、Node、Edge、Action、NodeValue、Tables均对应实际允许模块；本轮没有借假名义类型补数据。
10. caller ee0f1c4b09e0b6c9ba7d7520c85db11051405551只调用compose一次，以同一Work绑定；保留阶段无额外owner close/restore/ack。
11. source provisional、returned与caller result同对象关系单独记录；晚失败不改成成功。
12. 原结果仍为 ARITHMETIC_COMPLETE_LIVE_ADMISSION_REFUSED；acquisition prefix未进该NDU，physical_joint_law/full_objective/full_monetary_fee/live_owner_gap仍None。

## 未作通过声明的项目

TRACE_PROJECTION_BOUND=500000、alias8192、完整projection单件64MiB仍需按修后的实际表示核对。本轮没有执行trace投影或测量真实对象数量，也没有声称第二个正常容量失败已被证明。没有读取本次真实模型/owner数据，没有运行codec或归档。ROOT负责完整caller、DB/WAL、监督、末尾首错与具体RUN；本窄审不代替其门。

原V1及本finding均应保留。修订只需闭合表示/原件引用和失败保全，不需要新增科学模拟、修改425源或改变数值输入。
