# HIA 原生执行与 Colab 回收的成本复核

本报告只审阅已经完成的两项实验和原始回执，没有修改安装中的 HIA profile，也没有追加性能实验。机器可读口径、原始秒数和哈希见 `COST_ATTRIBUTION.json`。所有日期时间均明确使用 UTC。

## 1. HIA 的实际能力与本次执行范围

当前可调用的默认 Agent backend `hia-backend-v1` 不在其标量目录中提供浮点类型。这个接口限制不能推出 HIA 没有浮点能力。另有 R17 显式 profile `r50-gemm2x128-f32lifted-rne-v1`；本轮已在隔离研究 checkout 的精确 Hepta commit `11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc` 上实际恢复、检查并应用其公开研究补丁。没有改默认 worker 或生产指针。

补丁 SHA256 为 `9f63ff6018c58ec0dd36e094f5b3de381ce447b48bcd8028c5eb641651e26803`。一处被替换文件的旧版本哈希，以及七个安装文件的新版本哈希均逐项通过核对。执行过程为 HIA 源码解析与 Core 校验、直接生成 x86-64 object、GNU ld 链接共享对象、独立重新生成并链接全映像且对比完整 receipt/ELF、最后加载本次刚验证的共享对象。算术来自明确选择的 SSE2 leaf，Python 承担编排和 FFI。这里没有把 Python 包装本身称作 HIA 原生。

这个 profile 只接受固定两行、K=128、1≤N≤512、有限 F32 值精确提升到 F64 的输入；按 k=0…127 分别乘、加，不融合、不重排。本实验取原冻结 Q24 gates；它们精确满足 F32-lifted 域，转换损失为零。原保存系数显式量化成 F32 再提升到 F64，最大系数变化为 4.027547344520599e-7。这不是任意 F64 Newton 迭代器，也不覆盖 exp/log、完整 softmax 或梯度求解。

实际 workload 为 1,797 个 digits 样本的固定 gates logits，外加一行全零 padding，使行数可按二切分。原来只有 8 个有效 gate，被补成 128 个槽位，N=10。该选择是为了保持已经限定并验证的原 profile，产生 16 倍的乘加槽位冗余。它不是一个专为 8-gate 训练优化的实现。

原始结果：`hia_native_v2/native_first_run/result.json`；本次源和输入身份：`hia_native_v2/FREEZE.json`、`PROTOCOL.json`；完整构建和独立读回证明：同目录 `build_receipt.json`、`load_verification.json`、`program.o`、`program.so`、`core.json`。

## 2. 正负例和硬件信息

| 项目 | 实测结果 |
|---|---|
| 正向数值调用 | 每轮 899 次；三轮合计 2,697 次 |
| 独立控制 | 一个有效调用，N=0 拒绝，非 F32-lifted F64 输入拒绝 |
| 总原生调用 | 2,700 |
| 拒绝返回 | N=0 返回 1；域错误返回 2；两次均保持输出缓冲区全字节不变 |
| 完整输出 | 143,840 字节，与固定顺序 Python 以及本次 NumPy 输出逐字节相同 |
| 输出 SHA256 | `4c1d4e9609ea9f62d9ff90ed583bc976d0e159a5bcff5e017da6b0e7ec3bebe6` |
| 真实研究共享对象 SHA256 | `fb9a4d7078c8d34c856ebc77698e45b1e7009bdd62221ce80b66697cc7c1599e` |
| 模型拟合/优化更新 | 0 |

ROG 的事后只读清点报告 CPU 为 AMD RYZEN AI MAX+ 395，32 个逻辑 CPU，NumPy 2.3.5、Python 3.14.4。动态映射实际包含 `openblas-pthread/libopenblasp-r0.3.32.so`，完整路径和库哈希保存在 `hia_postrun_blas_identity_log.json`。不能把 NumPy 构建配置里 BLAS 接口的版本 3.12.1 误称为这份动态 OpenBLAS 的版本。

科学进程启动前设定 BLAS/OMP/MKL 线程环境为 1；NumPy 导入后以及 workload 完成后实际进程线程数均为 1。没有对计算中每一瞬间连续采样线程数，也没有使用原机器缺失的 threadpoolctl 做运行内库线程自省。CPU 型号和动态库清点是事后同主机、同解释器的只读证据，应与科学进程自身的前后线程记录区分。原 native-v1 尝试因缺少 threadpoolctl 在任何 HIA 编译或 native 调用前退出，原始失败被保留，native_calls=0。v2 没有安装依赖。

## 3. 性能比较的准确口径

| 路径 | 数值输入与批量方式 | 计时 |
|---|---|---:|
| HIA 第 1 轮 | 899 次 2×128×10，含 ctypes、状态检查和原生形状/域检查 | 0.043923396 s |
| HIA 第 2 轮 | 同上 | 0.044084086 s |
| HIA 第 3 轮 | 同上 | 0.044093976 s |
| Python 独立参考 | 全 1,798 行与 10 类，固定 k=0…127 的独立乘加循环，含 tolist 转换 | 0.042176092 s |
| NumPy | 一次 1798×128 与 128×10 的整矩阵乘法 | 0.000604549 s |

三条路径使用相同的补零数值输入，但 API 批量边界和验证范围不同。NumPy 只有一次批量调用；HIA 每轮跨越 899 次 FFI，并在每次调用中重复检查输入形状和数值域。Python/NumPy 共用的输入文件和域检查在它们的计时段之前。HIA 时间因此不是“只有汇编内核”的时间。FFI 单独耗时、域检查单独耗时和纯原生算术耗时均没有被隔离测量。

当前路径的中位数之比为 HIA/NumPy 72.92、HIA/Python 1.045。它们只是这一补零 workload、这次批量边界和实现路径的观测比值，不能宣传成 HIA 算术内核普遍慢多少倍，也不能推出经过重新设计的批量 API 会获得多少收益。只有三轮固定顺序样本，没有随机交错对照和置信区间，4.5% 的 Python 比值尤其不应包装成普遍统计结论。

可以从代码确认的成本来源包括 128/8 的槽位冗余、899 次 FFI 边界以及逐调用的输入检查；现有计时不足以给这三者分配百分比。ROG 真实执行证明了可用性和这个受界域内的有限正确性，当前路径没有证明性能优势。

构建时间也必须保留：解析/校验/emit 为 0.129514 s，独立 build/link 为 0.094443 s，加载前全量重新构建验证为 0.162073 s。完整 v2 driver（含导入、输入、上述构建、参考、三轮执行和文件保存）为 0.678013 s。它仍不包含仓库获取、RPC、归档和客户端下载。客户端 v2 dispatch 到完整归档读回的实际观察墙钟单列在 `COST_ATTRIBUTION.json`；该段还包含并行工作、轮询和环境重连，不可当作纯服务延迟。

本报告之后没有追加基准或修改闭合 profile。后续如要评估 native HVP/训练加速，需要先定义同数学域、同批量、同输入验证范围的候选合同；现在的材料不支持直接把完整高精度训练迁移到这份 F32-lifted GEMM profile。

## 4. Colab direct_edit 的科学与端到端成本

这项科学实验实际执行了 **2 次**。第一轮科学子进程成功、退出 0，但 transport 把文件写到源文件所在任务根目录，正式收集器只读取 cwd/work，造成科学 artifacts 没有被回收。首轮 stdout、输入前后证明、资源证明、候选/观测哈希和 release 记录全部保留。第二轮以新请求 `pft-direct-edit-80a60-20270102-recovery-v2` 复现；仅修正 transport 输出根目录，科学包 SHA 完全不变。

恢复后 F64 候选、F32 候选和 observations 的实际字节哈希与首跑 stdout 中的哈希全部一致。两次 result.json 的哈希不同；恢复文件包含本次计时。首轮 JSON 原件未成功收回，不能确认其全部字节差异只来自计时。可以严格确认的是三份实际回收的科学 payload 哈希与首轮记录完全相同；恢复 JSON 和保存后的候选均完整保留。

| 成本范围 | 时间/大小 |
|---|---:|
| 第一轮科学 child | 0.667749 s |
| 恢复科学 child | 0.668271 s |
| 两轮科学 child 合计 | 1.336019 s |
| 恢复科学 driver 内部 | 0.453250 s |
| 恢复 wrapper，含准备与保存 | 0.773244 s |
| 恢复 PLANNED 至 COLLECTED/released | 299.914738 s |
| 恢复 PLANNED 至本客户端完整字节验证 | 647.952568 s |
| 首版 transport 冻结至完整客户端读回 | 1,681.401555 s |
| 每轮冻结科学输入包 | 277,955 字节 |
| 完整回收证据包 | 617,220 字节 |

长墙钟包含入口源码上限拒绝、manifest 保留名修正、首次收集路径错误、明确的恢复复现、编排间隙、并行 HIA 工作、环境重连和字节下载。不能把整段时间都归因于 Colab 服务，也不能把 0.45 s 科学计算称作整个实验端到端耗时。这里只计量了确认的载荷字节；SSH、base64/JSON、协议和连接层真实线路总字节没有测量。

本次使用已授权标准 hepta-compute 的 private CPU600 文件传输协议。独立文件哈希、单进程 600 s 合同、实际 affinity/rlimit/nice、输入前后不变证明均可读；两个 runtime 的释放结果保留。Kaggle 的最新账户探测返回未认证，未改凭证或权限，也未创建定时任务。

direct_edit 的质量结果由父任务作独立数学审阅；这里保留它的完整约束：20 个编辑锚点成功、160 个指定保护锚点的浮点残差极小；测试正确数 347→373，同时有 30 个原错变对、4 个原对变错。F32 保存的保护残差约 1e-7，不能冒充 F64 或任意未观测输入上的严格零扰动。

完整文件与逐项下载校验：`direct_edit_cloud/MANIFEST.json`、`DOWNLOAD_VERIFICATION.json`、`outputs/`、`first_run/`；正式 router 记录：`direct_edit_cloud/collected_record.json` 和 `receipts/`。同源同数据的两次执行计数没有因回收修复而归零。
