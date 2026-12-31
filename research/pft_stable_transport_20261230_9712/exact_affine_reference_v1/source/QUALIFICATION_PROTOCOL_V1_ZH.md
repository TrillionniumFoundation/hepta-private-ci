# Exact affine-lift 新参考核：有限合成资格 V1

## 1. 状态、对象与执行授权

本包为准备完毕、待独立静态审阅的源码；写入、复制、哈希和 AST 解析不是资格执行。最终执行仅由主线程在全文审阅后派发一次。不得自动重试，不得据准备状态填写通过记录。

唯一对象是 `affine_contract.py`、`affine_linear.py`、`affine_lift.py` 中的有界精确 Euclidean affine-lift 参考接口。三个核心与 `CORE_API_V1_ZH.md` 均逐字保留此前已审快照。它求解固定同版 K/P/B/Y 的实数有理问题；不接模型、旧 472 项记录、真实 NPZ、checkpoint、HIA 或云执行。

API 上限为 d≤128、m≤44（保护≤32、目标≤12）、k≤3，允许同时处理 q 与 r 共 2k≤6 个 RHS。本资格只执行有区分力的小合成例；**不会执行 128×44、3 行最大实例，不据小例声称该最大实例完成、较快或满足某实际吞吐量。** 每次调用仍受输入位长、规范结果位长与算术工作上限约束，尺寸准入不保证其一定能完成。

## 2. 冻结、入口与来源

`SOURCE_FREEZE_V1.json` 的 `files` 精确列出九项：三核心、`affine_qualification_support.py`、`test_exact_affine.py`、`qualify_exact_affine.py`、原字节 `wire_process_cleanup_v2.py`、API 文档、本协议。主线程应把本 freeze 的完整 SHA256 作为命令行独立参数。执行器逐项核对 bytes/SHA，前后读取相同九项，不从目录通配读取额外模块。

新 operator 从已审 R1 `qualify_parameter_adapter.py`（13068 B，SHA256 `d8409045f3815a58bb4a49363b6173d21c21972c5026b88e5b35073d45dad41d`）派生，只改文件名、schema、子入口与新结果门。`QUALIFICATION_OPERATOR_ADAPTATION_V1.diff` 保存完整差异。原 R1 及旧 cleanup 不改；cleanup SHA256 固定为 `68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2`。

资格 fixture 的 parent/feature/protection/objective/order/lineage 摘要均由明确带 `SYNTHETIC/` 标识的文本产生，绝不冒充实际参数来源。独立 helper 根据公布的数值规范自行编码 problem SHA；不是调用生产摘要函数给自己生成 oracle。哈希仅绑定提交的字节与声明，不独立证明模型来源、物理应用或 F32 cast 关系。

待主线程填入 freeze SHA 的唯一命令形态：

```text
python -I -B /dev/shm/pft971240-exact-affine-reference-v1/qualify_exact_affine.py --freeze /dev/shm/pft971240-exact-affine-reference-v1/SOURCE_FREEZE_V1.json --freeze-sha256 <完整冻结SHA256> --out /dev/shm/pft971240-exact-affine-reference-v1/qualification_v1
```

输出目录必须不存在；不得用同名覆盖旧失败。文件 `TEST_SOURCE_ENOSPC_PARTIAL.py.txt` 是此前磁盘满时留下的 4096 B 非完整源码，只作失败历史保留，**不在执行 roster，不 import，不作为资格源**。当前完整 `test_exact_affine.py` 为另一路径新建的可审源；历史不冒充最终字节。

## 3. 固定调用账本与 oracle

全部输入为新建的小型 Python 标准库对象；不读取真实数值数据。精确预期主要为文字证明中的手算常量，左零见证另以独立直接矩阵求和核对，绝不把生产返回值再次当预期解。

| 组 | 公开入口 | 正常返回 | 预期拒绝 | 区分点 |
|---|---:|---:|---:|---|
| general_prior | 1 | 1 | 0 | 非零先验与核空间分量；修复可行点不同于全局最优点 |
| dual_and_physical_axes | 2 | 2 | 0 | 冗余约束 cross terms、物理行块、目标配对只计一次 |
| exact_unreachable | 1 | 0 | 1 | 原约束不可达与独立左零见证 |
| rank_zero | 2 | 1 | 1 | 零秩可达/不可达；已可行 Y 不被误报最优 |
| stale_null_component | 1 | 1 | 0 | 陈旧行块组合残差为零仍有正最优差 |
| six_rhs | 2 | 1 | 1 | 3 输出行、6 RHS 共用 singular Gram；第三行不可达不跳过 |
| explicit_dyadic | 1 | 1 | 0 | 明确 dyadic 输入、精确一般先验恢复 |
| stored_finite | 3 | 3 | 0 | 1/3 的实际 F32 残差、负零、最大有限 F32 |
| input_and_context_rejections | 14 | 0 | 14 | 类型、位长、版本、摘要、轴、覆盖、尺寸、目标 shape |
| stored_rejections | 4 | 0 | 4 | 长度、原字节 SHA、Inf/NaN 与 partial decode 账本 |
| late_bit_cap_and_trace | 2 | 0 | 2 | 真正晚期规范结果位长超限；非空 trace 原样拒绝 |
| work_cap_fault | 0 | 0 | 0 | 下述 1 次独立内部 helper 故障入口 |
| 公开 API 合计 | **33** | **10** | **23** | 无旧 suite |

最后一组另有 **1 次内部 Work.add 故障入口，1 次预期拒绝**。总观察入口 34、返回 10、预期拒绝 24；公开入口与 helper 入口分别保留，不能写成 34 次公开 solver 调用。

正常返回在后续断言前记账。生产 trace 区分 attempted/admitted/returned/validated；超位长已经算出的结果计 returned，但不计 validated。任何组失败仍保留已有观察和全部 partial trace，不自动重跑。

F32 `0x3eaaaaab` 精确值为 11184811/33554432，约束 3x=1 的精确残差为 2^-25；这是对给定原始位值的实数检查。资格不执行 native 浮点乘法，也不把理想最优 1/3 与给定位值称为已核验的 cast 关系。

## 4. 两类有界失败的真实含义

晚期位长控制为真实的 13×1 Gram 运算：取 13 个不同质数 2,…,41，K_i=1/p_i^360。每个输入分母位长≤2048；平方和的规范分母为所有 p_i^720 的乘积，因为逐个质数取模可证分子不被任一 p_i 整除。该乘积位长超过 32768，故生产逻辑应在 Gram 阶段以 `RESULT_BIT_CAP` 失败。此控制未改任何生产常量、未跳过实际算术、未进入 Gram 求解。

工作量上限控制是**明确的内部状态故障注入**：将一个新 trace 的 admitted 基线设置为 WORK_CAP，再调用一次 Work.add，核其在算术前拒绝。它不证明已经执行过 150 万次运算。记录中保留注入基线与实际增量；汇总 `actual_major_operation_totals` 只加公开调用的真实 trace 与该 helper 的增量，严禁把注入数算成实际工作。此处不修改生产 WORK_CAP、函数或全局常量。

核心输入规范位长 2048、每个规范 Fraction 结果位长上限 32768、每次调用 admitted 工作上限 1500000。乘法/加法/除法产生规范结果前允许较大的临时整数，不能把 32768 写成所有 Python 临时整数上限；详见冻结 API 的逐运算范围。该账本是显式参考算术账本，不包含 Python/GCD/哈希/序列化的全部底层机器操作；完整 CPU/wall/RSS 另报。

## 5. 唯一子进程、预算与终态

执行器只创建一个自有 child，以 `python -I -B` 调用新 test。测试在标准库与新模块载入后安装 audit hook，拒绝进程派生与网络；fixture 全在内存，允许的写入只有 create-only 控制结果与 parent 预开的日志。这里不宣称操作系统安全沙箱或文件系统全面隔离。

| 资源 | 固定值 |
|---|---|
| CPU affinity | 1 个已允许 CPU |
| child CPU | soft 10 s / hard 12 s |
| child address space | 256 MiB |
| 主等待 wall | 30 s；晚观察到的终态不能消去超时 |
| owned cleanup | 额外有界 5 s，原 wait4/kill/reap helper |
| child 每文件 OS 写入硬上限 | 512 KiB |
| CONTROLS 接受上限 | 256 KiB |
| 每份 stdout/stderr 接受上限 | 64 KiB，等待中检测 |
| 最终 parent receipt / fallback | 各最多 128 KiB |
| 单份冻结源读取 | 64 KiB，cap+1 探测 |
| 九项源总大小 | 192 KiB |
| freeze 读取 | 32 KiB |
| parent 总实际返回读取量 | 1 MiB，含失败读取和探测字节 |

只有已取得的 owned PID 才执行 cleanup。**Popen 已尝试但未返回 handle 时，不推断没有执行；terminal unknown，完整 child CPU/RSS 不可用，保留已观察成本，资格不能成功。** 一般异常/超时/信号/输出过量均保留失败记录。无重试、无采用旧进程、无云资源派发。

完整 child CPU 与已 wait4 的 RSS 由 operator 汇总，导入、fixture 准备、精确求解、trace、JSON 输出均在 child 成本内。test 内部 body CPU/wall 只是子范围，不替代完整成本。parent CPU/wall 截止 cleanup、来源与工件读取之后、最终 JSON 序列化/写入之前；parent cleanup CPU 不能加入 child CPU。未知完整成本写 null，不伪造零。RSS 是等待返回的进程 peak 指标，不宣称精确全系统同时占用峰值。

## 6. 接受门和结果范围

同时要求九源前后不变、owned exit 0、已知完整 child 成本、未超时/日志预算、无 accumulated errors；控制结果为 12/12 组、33 公开 +1 helper、10 返回 +24 预期拒绝、生产常量不变、注入基线排除、真实参数/NPZ/模型/旧 suite/云调用全为 0。成功只说明这一冻结源码在这一有限新控制清单下通过，不证明所有允许尺寸/位长输入必成功，也不证明真实 checkpoint 兼容或性能胜利。

准备包可先保存 Library；完整实际结果必须在唯一授权执行后另存，不将准备 SHA/AST 或手算 oracle 写成实验结果。Git 发布由主线程负责。
