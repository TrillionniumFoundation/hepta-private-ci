# q+ 首错后 P* 继续的单次控制流回归

## 固定范围

此脚本只验证 V2 的失败隔离。输入为已固定的完整科学源码、SOURCE_FREEZE、脚本自身 SHA 和真实运行时入口身份；不读取 MNIST 或原概率，不调用 qualified compiler，不构造模型、不采 RNG、不计算新数学案例。原 V1 原件不变。

固定 1 个场景、15 个具名检查。将实际 path_score.batch 协调器调用 939 次，每次只有 1 条人工输入，id 为 -(ordinal+1)，原 q mask 固定 baseline=true、edited=false。terminal_quality、pstar_input、pstar_reconstruct、metrics 用显式常量 mock；compile_input 只在第一批被调用，确认实际 PSTAR 文件已由原 save_arrays 写出、flush/fsync、身份读取后，抛出一次 ValueError("injected_single_qplus_failure")。随后 938 批不得再调用该 mock。

15 项检查覆盖：恰一次 q+ 调用；原首错；恰一次失败事件；939 个 PSTAR 文件；939 个 BATCH 文件；1878 次 P* 指标调用；1878 条审计；全部 q+ 指标缺失；全部 P* 指标及先保存标记保留；1878 个 NPZ 实际回读后 P* 值/有效性正确；原 mask 不变；只有首批尝试 q+；全部新 counts 保持未编译哨兵；全局 q+ 失败时无任何组均值；无任何配对均值。最后两项使用固定全有效常量表，专门验证不会因保留局部 q+ 行而偷偷生成失败总体的均值。

## 身份、退出与保存

仅解析和导入已核科学源码；自身 SHA、完整源码清单及解释器/NumPy/fractions 三入口首末相同。-I -B、optimize=0、__debug__，保留 venv site，指定 fresh pycache 且结束为空。输出与 source、cache 不得重叠，均为新路径。内部60秒合作时限、外部 H90秒、CPU100%、512MiB、nice10。没有新通用子进程或模型外层。

预期产物为1878份合成 NPZ、全部 SYNTHETIC_AUDIT.jsonl.gz、RESULT.json、MANIFEST.json。RESULT 的 passed=true 仅在15项通过、恢复全部被替换函数且首末身份闭合后成立；仍必须保留真实 H exit0、完整stdout/stderr和双EOF。异常或超时保留 partial/真实失败流，不能自动更换身份重跑。脚本不另造成功占位；写入或最终 deadline 失败以外部真实退出为准。

本回归不证明数学核、真实10000输入分数、全部底层I/O可抢占或整机原生闭包。正式完整评分另用1800/1920秒绝对时限、1GiB预算；本回归的合成文件和成本不合并入其科学工作账。源码发布及身份核对完成后由 root 执行本冻结请求，不要求新的用户许可。
