# 真实 147 参数投影核心：独立静态审阅

## 审阅范围与结论

完整读取数学合同及 11 个 Python 核心文件，具体身份在 `INPUT_PINS.json`，原字副本在 `snapshot/`。另核对原 `joint_deploy.original.py`（SHA256 `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`）、原 numeric profile（`184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`）与三份复制身份。

本审阅仅阅读源文本、保存其字节身份和进行数学推导；没有导入目标模块，没有执行合成资格、oracle、投影、精确矩阵点积、head/Actor 或新的策略评估。尚未收到完整 runner、外层启动器与最终协议，所以这不是整事件的执行准入。

在当前核心中未发现阻断性数学或实现错误。以下结论都以最终 runner 正确封闭读取域、落实冻结预算、先完成资格与父字节基线验证、保留失败并按预先规则选择候选为前提。

## 已核对的核心关系

1. **完整约束轴。** `ExportInputs.build_oracle` 从每个状态全部六动作的精确 advantage 独立重建严格负优势集合，并要求保存半空间的 `(state,action)` 顺序逐项相等。anchor 必须等于保存父动作；block 与符号由六动作实际映射重新核对。当前浮点 oracle 保留包括零法向在内的全部行；`qualify_all` 又按原全状态与全行轴检查每个候选，没有因为只计算需要的非零 block 点积而丢行。

2. **安全 tie 合同。** 对早于父 anchor 的 unsafe 动作，导出采用原 score gap 一半的正 margin；对晚于父动作采用非严格约束，tie 由 first-legal 保留父动作。因此替代半空间在理想实数模型中足够拒绝负优势动作。这里的 gap、margin、bound 已由固定导出身份绑定；它不是完整安全参数集合，也不能直接取代实际 F64 赢家核验。

3. **真实参数字。** `MUTABLE` 正确对应三行各 48 权重及 body bias 索引 192..194；Belief 的 49 个 body 字逐字保护。候选先用两个分开的 F64 乘法/加法物化，再把实际候选字与父字分别精确解码并相减。alpha=0 直接复用父 body，保留 signed zero。四个固定 alpha 的 body 去重仍保存全部轴索引。

4. **精确二进制算术。** 有限 binary64 的正常、subnormal 与符号零解码正确。规范化、移位前位数界、乘法前位数界以及计数/时间检查不会把舍入误差混入 exact 结果。按需 block 点积使用同一个保存 H48 加精确 1；零 block 不需要计算点积，但原约束仍逐行检查。规范 dyadic bound 的检查与这里所有 score-gap 约束匹配。

5. **对偶下界。** 对任意非负保存乘子，`lambda*b − (A^T lambda)*d − ||A^T lambda||²/2` 的符号正确。A、b 来自原选中稀疏行，d 是实际参考字与父字的精确差。乘子无需已经达到浮点 solver 的最优或 stationarity，该式仍是整个线性可行集的弱对偶下界；加上半径只缩小可行集，下界仍适用。精确可行候选的 objective−lower 不得为负。浮点容差停止没有被当作 exact 最优。

6. **原 cached-head 计算。** 原 AST 仅以保存 H48 替换内层 `np.tanh(...)`；恢复该节点后 AST 必须与原 out 语句一致。外层 4×48 matmul、独立 bias、原 sigmoid 和完整六 Q return 保留。network 与 hidden 要求原 F64 形状和连续布局。父 baseline 检查全部 Q 字与动作；候选检查全部实际赢家的 canonical advantage 和三个固定 Q 字。字节基线是必须运行的真实工作，不能用环境 profile 相同代替。

7. **own 策略评估。** 严格向后的归一化边使前向 occupancy 正确；子状态在枚举到达前累加父流量。新策略访问分布下非负优势总和等于根收益差；终点 canonical 奖励与立即费用累计给第二个独立期望恒等式。代码逐世界核 terminal mass=1、expected visits≤7、gain≥0、两种精确返回相等，并将新的 177 次 occupancy 评估计入工作量。该恒等式不涉及 independent law、完整支付尾风险或生产资源价。

8. **合成资格设计。** 源码将 dyadic 运算与独立 Fraction、稀疏行与独立 dense 参考、dual lower bound 与独立 dense 算式对照；包含不可用单个 F64 表示的真实参数差、极端有限字、subnormal、protected signed zero、非法值、两块与零块。旧 active-set solver 原字为已审 `1c2503e6…37b5`，新 integration fixture 的理论投影和乘子可闭式核对。这里仅审测试设计，未运行这些测试，也不预报测试已经通过。

## 最终封套仍须核对的边界

- 所有输入、源与原 numeric profile 必须在 runner 的冻结清单中；完整 177 世界/76,984 状态和 protected/source pin 要保持不变。
- 线程变量必须在 NumPy 初始化前固定；profile、原 AST 资格与必要模块的加载顺序必须和 open 白名单相容。stdlib 或 NumPy 的延迟加载失败必须保存为原事件失败，不能修改活跃源码后重跑同身份。
- exact Fraction 文本的整数转换限制、整体 CPU/墙钟/输出 reserve、异常输出及原 H durable/full-log 边界由 runner/launcher 落实。核心的内部检查不能替代外层硬限。
- 所有候选的完整 exact 资格结果应先保存；按预设 objective/alpha 次序进行真实 head 检查，不能根据根收益另选方向或阈值。父 fallback 的成功不等于非零收益改进。
- 在实际获胜动作通过所有状态检查后，只能得出此固定 own-law 下的策略改进保证；实际正根收益还须有正优势状态被候选访问。independent/CVaR/NDU 与未曝光验证仍是独立后续问题。

当前没有向原源码写入修改，也没有执行任何新科学事件。
