# NDU 连续两端点主动选择：实际 15 例

接口 `search_affine_line` 接收同一精确联合场景 law 和两个 simplex 端点，主动生成有理权重，再用原 `bound_affine_simplex` 对实际所选组合计算整个 simplex 的差距上界。随机共同费用留在每行 offset 中，保留与输出方向的协方差。

严格凹分支采用有向平方根包围的左端点，因此在固定声明 law 上，所选 NDU 不低于起点；非精确根保留 `beta * variance(direction) * root_width**2 / 2` 的线段差距。线段差距和全 simplex 差距是两个不同字段，不能互换。

## 已执行的新案例

原单次执行 a8abdd/session94831，原终态 2f0b74 exit 0；根保存数据核验 8b4290 exit 0。15 测试全部通过：12 正常返回、3 预期拒绝，1607 次 checked arithmetic、15 次整数平方根。源和解释器执行前后逐字相同。完整 RESULT 为 304797 字节，SHA256 878d57afe14239504ac3f3a9ee97366cc63dd56d5dd9c58ead8385d13c239c18。实际工作计时 117295094 ns；这是这批固定回归的计时，不能外推大模型性能。

正、反方向均选择 `(7/8, 1/8)`，NDU 精确为 `9/20`，全 simplex 差距为 0。非 dyadic 最优点保留 `1/4096` 线段误差上界。共同随机费用改变协方差的案例、风险中性、零方向方差、B=0 与 B<0、零均值、根位于边界外均有新回归。另有一个 line gap 为 0、simplex gap 为 1 的反例。浮点参数、bool 精度与第二矩 257 位拒绝均保留原错误，最后一个保留触发拒绝的 22 项操作。

## 接口与范围

新模块只依赖同目录原 `finite_cost_envelope.py` 和 `affine_simplex.py`；二者内容与原已执行版本完全相同。原上限仍为 256 场景、16 维、256 位 Fraction、联合 50000 checked operations。成功搜索最坏 45338 次 checked operations；这不是全部 CPU 指令计数。新模块和新测试采用精确 Fraction，不使用浮点优化器。

测试使用 `test_affine_line_search.make_suite(report)`，其中 report 是一个新的空 dict；随后交给标准 `unittest.TextTestRunner`，保存 report 中的完整调用 journal。冻结 owner 是原单次执行的证据源码，包含该次绝对路径与 create-only 身份，不能将同一身份重复派发。源码原证明的 SOURCE_ONLY 标签记录封存时刻；实际结果由本页与 ROOT_ACTUAL_ACCEPTANCE 分别更新。

本版本完成一个方向上的主动选择，还没有实现整个 simplex 的有限轮优化控制器。所有 `physical_law_admitted`、`paid_cost_admitted`、`physical_affine_execution_admitted` 均为 false；数学场景回归没有执行模型、训练或提供方请求。
