# 真实分片统计到原生候选：独立行见证核验协议

日期：2026-12-14。本协议在输入转换和首次原生执行之前写入。只增加隔离的 example 和本目录，不修改已冻结的数学或原生核心模块。

## 信息条件

原三阶段实验由 ROG 和 Colab 分别生成 384 行，采用实际回收的 packet，仅通过统计量形成同一个 768 行 canonical Gram/RHS 与 Fraction 最优参数。本核验保留那些原始记录。

原生 `HeadStatisticsV1` 仅能通过 `from_rows` 生成，不能从外部矩阵直接构造。本核验在验证宿主重建冻结合成行，要求它们的 Q48 统计与真实 packet 的 canonical 统计逐整数相同，再使用已有 `compile_head_ridge_v1`。因此它是带完整行见证的原生一致性连接，**不是只凭网络统计量的原生导入接口**。语义摘要用于内容绑定，不证明服务 encoder、教师真实性或部署权限。

## 冻结输入与目标

- 来源是实际 ROG/Colab 回收包中的 common、两份配置和 packet，以及实际 oracle 结果；逐个保存原始字节和 SHA。
- n=768，feature width=8，附加 bias=1，动作顺序 call/put/continue，generation=17。
- 原九行三列 prior 不变；lambda=1/16，loss 按 n 取均值，bias 同样正则化。Q24 输入乘 2^24，Gram/RHS 乘 2^48，必须精确整除，不允许近似取整数据。
- 声明独立 synthetic identity encoder 与对应 feature/normalization/target digests，不冒充真实服务 encoder。
- 非 action 的 value/uncertainty 权重均为零，bias 固定为 1/8、1/4，abstain threshold=1/2；这些额外原生表示坐标不参与原 peer action 目标。
- 在看到原生输出前固定改动预算 `4*2^48`，每 action 参数误差上限 256 个 Q24 word；没有根据返回候选放宽预算。
- 七个 consumer probe：四个固定分片边界行（全局索引 0、383、384、767）、零向量、全一向量，以及按原 Fraction 第一个 action 系数符号构造的幅值 8 向量。所有 probe 只检查已有 native consumer 行为，不是任务质量或留出泛化评价。

## 验证顺序与通过条件

1. 转换脚本校验输入原字节哈希、actual oracle passed、两 packet/common/candidate 的 canonical digest 与关系、精确数据生成律及两端实际记录的 raw canonical rows SHA。保留原生输入文件、精确预期文件和转换检查结果。
2. 新 example 只从受限 JSON 读取；所有字段拒绝未知键，输入限 16 MiB，最多 256 个 packet 身份、16 个 probe。继续复用现有 prior、objective、head、row、statistics 验证。
3. Rust 从行构造的 n、完整 Gram、action-major RHS、统计 digest 必须与绑定输入一致，之后才能编译。
4. 独立 Python 检查真实 Rust 输出的候选 canonical digest、统计/先验/目标 digest、完整整数 normal residual、整数向上参数误差界与改动预算；每 action 的实际参数相对 exact Fraction 最优点的欧氏平方误差必须在返回界内。
5. 核对 value/uncertainty 行不变，七个 probe 的整数累加、一次向零截断、范围拒绝与 action digest，严格匹配原生 consumer 的结果。
6. 做两个具体破坏控制：一个绑定 Gram 元素加一必须在行见证比较处拒绝；改动预算设为零必须由既有 TrustRegion 拒绝。控制输入单独保存，不改主输入，不扩大成随机测试矩阵。
7. 使用已有 `just fmt` 和项目 `just test` 入口；真正编译和运行在具备完整工具链的 ROG 上进行，保留 commit、源码、binary SHA、命令、退出码、stdout/stderr。不得把准备输入成功或本地 Fraction 运算当作原生执行成功。

源码或规则若确需修订，必须保留首次输入/输出并说明；当前协议没有预设成功结果。整个入口不安装候选、不推进 generation、不调用 owner adoption 或 action execution。
