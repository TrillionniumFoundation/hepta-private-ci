# 保留前缀实数包络：根审阅

审阅对象为 source manifest `d5f4b6e5f4e502f5dec096988d97fbf28eb470951fa84ae75c77f912ba8c0e11` 的全部 21 个成员和 manifest 自身。全部源码、固定协议、输入绑定与数学说明已逐文件阅读；静态检查只使用 AST、compile-without-import、字节及归档校验，尚未执行资格或 fit 包络。

## 数学方向

boundary 更新与旧 QVI 的 `b'=b+DT*RELAXATION*(target-b)` 对应。原初始化只有 body[68:76]、adapter 与 encoder 决定初态，因此在它们固定后，放宽 body[0:68] 和两个 driver 的后续边界可达集合覆盖声明的 78 维类。实际 readout 使用全部 8 个当前 boundary，而非早期 QVI Rollout.features 的均值/末态拼接；已核对 all_boundary_core 的实际接口。

初始 binary64 字作为精确有理初值，后续为实数算子。SPAN 使用已解析的实际常数字，不换成 LOW/HIGH 字的精确差。96 位 dyadic 投影对负值也分别向下和向上；基本四则、exp 的正项余项、log 的奇次级数余项和反号分支，方向一致。固定 512 定义域或位数/操作限额超出时返回失败，不外推近似。

终端联合 label/image 原子保持绑定。MSE 的区间下界进入同一组加权 image 因子，随后构造 B 和 A；减去的是 bounded simplex 的精确最大值上界。贪心交换证明及 Fraction 实现一致，不能把一般浮点可行解替代这个最大化值。根节点另算完整 joint moment 上界以定义 Emit3 参考。

费用使用累计 4/22/40 单位，独立 Emit3 为 3 单位；停止概率沿相应 actor 区间取线性端点。丢弃时间、样本和 head/actor 间的相关性扩大集合，使矩下界更小，方向安全但可能无法排除。cohort 先平均指数矩再取 log。严格判定使用 Fraction 的 `Z_lower > upper(exp(-4*margin)*Z_Emit)`，没有借用旧机器 scalar score。

## 输入与首次执行

只接受原 segment01 完整 ZIP 的固定 SHA 和长度，随后校验 phase manifest 与两个 NPZ 的字节；原 NPZ 在解码前写入本次原件。NPY parser 只接收固定版本、C-order、小端 f8/i8、完整 shape 和长度；不使用 pickle 或 NumPy。全部 16 个 context 及冻结权重先准入，再启动区间计算。旧 selection、evaluation、517 输入和机器输出数组不解码。

监督器是 manifest 成员；在科学进程启动前验证全部源并复制读回。evaluate_fit 必须绑定同源且同 host/Python/executable 的已完成首次资格原件。输出目录 create-only；stdout/stderr、失败前缀、终止状态、source snapshot 和归档校验都保留。固定等待预算从 Popen 调用前开始计账，Popen 返回耗时从 wait 余量扣除；这不是对进程创建、磁盘 I/O 或归档耗时的硬实时保证。

每个已返回超越函数区间及 terminal/LP/停止结果有原始记录。抽象运算计数不是底层大整数操作数；16384 位检查不控制临时整数产品的硬内存峰值。120 MiB 工作原件及 8 MiB 失败保留额与 128 MiB ZIP 运输门含义不同；后者在完整归档保存之后判断。

## 准许范围与仍未闭合的项目

根审初次阅读未发现数学不等式的方向错误；后续独立复核发现两项须在首次执行前修复的工程缺口。第一，聚合后的精确 Fraction 分母经多次乘法/混合增长，直接送入 log 的 40 项级数可能在显示 CE 时超过固定 16384 位上限。只对显示 CE 输入先作 96 位外向区间投影，可保持严格 Fraction 决策不变。第二，资格准入须校验原归档内 source manifest 与全部源成员，而不能只核 RESULT 中的 source SHA 字符串。原 d5f4 候选和 Library ZIP 保留，当前尚不执行。

修订源码、独立复核和完整 Git 冻结完成后，才可运行唯一一次 78 例资格；成功原件保存后，再执行唯一一次 fit16 包络。此次授权不包括增加精度、延长限额、重试同版、重新训练或打开 selection/evaluation。

无论首次结果如何，`machine_enclosure` 必须仍为 `not_established`。本片不包围 NumPy 实际 libm/BLAS/FMA/FTZ、质量/费用评分舍入，也不等价于连续时间的 400-state 物理证明。`not_excluded` 仅表示此包络没有排除；它不构成可行参数见证。该有限 fit 队列不能证明总体性能或真实媒体上的架构收益。

实际运行是否通过，将在完整首次原件之后另行记录；本审阅不预先写入通过结果。
