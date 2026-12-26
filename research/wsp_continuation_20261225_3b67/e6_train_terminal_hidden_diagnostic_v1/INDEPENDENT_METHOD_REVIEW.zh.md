# 终端/隐藏缓存诊断：独立只读静审

结论：在下列固定来源和明确的必要条件范围内，未发现阻断 tiny 资格或随后另批只读 data 入口的数学/实现错误。本审查不授权执行，也不是 tiny 或真实缓存结果。没有导入本包、NumPy、Actor、reference；没有打开任何原 TRAIN NPZ、运行测试、解压数据、求解、重算PMF或读取TEST。

## 审查原件

本次完整读了 geometry、scalar_decoder、cache_reader、diagnose、environment、evidence_io、ENTRY、test_tiny、PROOF、PROTOCOL、两REQUEST、固定用例/计数、环境与命令合同，以及固定 joint_deploy/common/graph 原源码。用标准库只核来源字节：FREEZE 的23个成员、PROTOCOL的22个 source pin 全部吻合。

- FREEZE：3750 B，`84bb397cc4f8f8a114193eb4a4fd6f654d93166eedbb4284fac1667e8b80da5f`。
- PROTOCOL：19919 B，`53b63787ed37ec06cfa1f86a60cb31b5183ade7b3eeac8f389347c8c7b466239`。
- geometry：5985 B，`b4a4c9a7f6ee78020f096e94035d40504dbe1b5c8ef60ca2b944041fed366b98`。
- scalar_decoder：5886 B，`1628156ef0ba250816d7179451ffe41c811806318ed7ffd8d885daf1e3009791`。
- ENTRY：16842 B，`8154c720ca72efd42de6c8cd583aa5db4a370621756d396e877f038ed63165b0`。
- diagnose：11387 B，`d8f52741709baff9ca47d0b1b9035cf42e01a7a06fcfea55988ccf3eb94c46db`。
- test_tiny：10810 B，`e124ddaa664b66d60319740ce7b3b0ddbec900579d743ae090e5d865bac6fda8`。

## 数学检查

固定posterior字与合法terminal mask后，总argmax若为terminal，它必为合法terminal内部最低索引winner。因此不同terminal目标在该Q-only接口下点态不可达，与R无关。相同terminal目标只是必要门通过；不推出共同压低Q、保护其他状态或实际F64可实现。7个已为terminal的原动作若被要求切换，来源一致时确应全部违反这一必要门。

Q目标半空间的法向为目标块+h，Q竞争者块−h；terminal竞争者没有可编辑块。RHS用实际缓存六个分数字的精确差，不替换成原权重的实数点积。低索引竞争者用严格 `>`，高索引用 `>=`，与原最低索引argmax一致。两个Q块互不重叠，所以法向平方范数为2||h||²；单块为||h||²。末坐标必须为精确正1，实际Q法向不为零。

单边下确界 max(r,0)²/||v||² 正确。严格边r>=0不取到下确界，包括r=0；严格r<0在零改动取到。零法向的严格/弱可行条件正确。diagnose中 max-L 聚合在同值遇严格未取到边时保留 `>`；这是各边必要界的最大值，不是假称共享147维最优值或解。

alias以同tick、同h精确值分组，±0规范化只用于实值相等；实际字节相等单列。只有同h、同全部六个基线锚、同mask且目标不同才报告共同理想矛盾。仅h相等而锚/mask不同不判不可达。没有把改变目标之外的保护行或零占用行补造进来。

## 原标量路径与缓存范围

source capsule在SHA门之后复制原 static sigmoid、`p=float(self.sigmoid(out[3]))`、q/belief/logit表达式以及原graph的argmax表达式。它不导入完整Actor。传入的4字数组明确为 `<f8`；三个Q输出逐字保持缓存前三字。Python float terminal表达式和原np.clip±700保留，没有改成logit符号、另一个sigmoid或向量化公式。全mask和terminal mask的实际NumPy argmax另与精确实值最低索引argmax对照。

旧缓存没有单独保存p字这一限制已经正确说明。profile匹配、原动作复现和原AST不会自动成为所有环境的libm/BLAS精化证明；实际注册表为空。对应点态不可达结论只适用于posterior/decoder固定类，147理想边界不直接排除未资格的机器舍入行为。

NPZ读入仅解压parent4/hidden49，另五成员只有容器身份，未解释内容。NPY格式、列宽、dtype、C序、完整payload和物理索引均有门。exact-fee只保留行身份，不重写原Actor的charges。每个正占用物理节点去重，且要求其别名mask、原动作、tick一致，再进行一次标量重放；目标由原已pin choices读取，没有重新选目标。

## 入口、计数及失败

tiny/data有不同原key和独立root批准。data要求同freeze/protocol的tiny完整成功原件及同job可信 succeeded/exit0/durable/complete/publication终态；原件前后再核。新模块从已经核过的缓存字节加载，外层request/approval/hash、source、原解释器、原NumPy profile、输入及输出门都有完成前检查。

手工逐方法计数与源码一致：12方法、57个显式call入口、27返回、30预期拒绝；scalar调用8、两种argmax各8；原source AST请求5/返回3。计数排除了内部Fraction操作，没有把源抽取算成模型forward。data上界1386个唯一正占用物理节点不是预报实际执行数，正式结果必须用观察值。所有91个Q目标保留；无半径选择、fit、LP、DP、PMF或新后继占用计算。

命令模板在Python启动前设置六个线程环境为1；`-I -S -B`、只加既有site、原profile前后匹配、实际cgroup与affinity检查构成明确的有限运行合同。所有模型/采纳decision保持null。任一after失败不能形成通过。硬kill、输出cap或finalization自身异常仍可能没有完整RESULT，必须依赖外层可信失败/未知终态，不得把缺失报告记成模型REJECT。

一项非阻断计数解释：cache_reader的 `npz_containers_opened` 在两成员均解析完并关闭后才加1，因此失败前缀中它实际表示完成选择解码的容器数，而不是所有ZipFile打开尝试。公开解释应按这一完成语义陈述；输入原NPZ文件读取的attempt/verified-completed计数另有字段。此项不影响完整成功的128计数，也不构成新的执行授权。
