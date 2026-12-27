# 参数舍入与 promoted forward 路径归因

2026-12-19：本地可执行候选已冻结，未由本任务远端部署或执行模型。主代理审核后首次启动。既有全参数、精度诊断和冻结J纠正的科学源码及原数据保持原样。

## 固定实验

固定原 adaptation rows[0,1]、labels[285,190]、原76块完整J及原2×2 Gram。只取三个epsilon按原顺序的point indices[0,11]；历史主结果SHA为fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5。缺点或身份不符即拒绝，不能换点。

同一独立clone比较A=原RN64加法后RN32字值精确提升F64，B=原父提升F64后加同一个原J/已记录dual方向。不重求系数，只核K乘nu与z。完整参数数组仅在内存，磁盘只存logits NPZ、字值摘要/差异计数、恢复及成本记录。

GPTNeoX attention softmax和RoPE中有显式F32运算，因此只能称promoted parameter/logits路径。源码范围及clone额外tensor属性见SOURCE_AUDIT_ZH.md，归因恒等式见THEORY_ZH.md。

| 操作 | 固定数量 |
|---|---:|
| 六点A/B clone前向 | 12 |
| clone父before/after | 2 |
| 原F32父before/after | 2 |
| 普通前向 / prompts / token访问 | 16 / 32 / 4096 |
| clone安装 | 12 |
| 原模型候选安装 / 新AD / JVP / section求解 | 0 / 0 / 0 / 0 |

原loader两次parity probe另列账。原F32六个候选值来自历史artifact，本次不重跑。只用原两行做模型观测；准入仍读取固定calibration文件、原J与六点及父控制artifact，不引入新质量集。

A−B在同一promoted路径下隔离权重取值差异；历史F32与A还跨执行时刻及路径。父控制不一致记录path_control_qualified=false，不重跑、更换目标或冒称协议未执行。完整协议与控制是否一致分开报告；不宣称纯Taylor曲率、整球误差界、收缩、全局最优或训练加速。

## 身份与启动边界

SOURCE_FREEZE：ff49f83180df7f8d60365b931f8511558c31ff90ed8ca322f64df71fce67fe2c。24个固定源另加manifest，共25个ZIP成员。沿用原兄弟目录布局，原11科学依赖逐字保持；builder另核旧纠正19源均仍匹配旧manifest。

stdlib launcher在ML导入前检查24源与两份实际安装的Transformer源文件SHA/大小；导入后绑定module.__file__。原输入、每块J的文件/array SHA、shape、dtype及固定历史artifact在模型加载前准入，结束再次核验。原模型与clone的完整字值/已登记状态核验和恢复失败必须报告。

ZIP：forward_rounding_attribution_bundle_v1.zip，83,472字节，SHA0d15ebd13201b286ef888b9929b2ea885beab5f26e75bb7345072ebb0d901cc2。

本地目录：/tmp/pft_53fa14228509_forward_rounding_attribution_deployment_v1/。deployment/LAUNCH_ARGV_TEMPLATE.json的SHA为8437cc2a4f2704011f764f92214455f1cecf20c0958583b0171b40cff4d08fb1，含分别执行的验SHA解包和bootstrap argv，builder不远端调用。

远端根为/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219；新bundle/run/supervision名称分别为forward_rounding_attribution_bundle_v1、forward_rounding_attribution_run_v1、forward_rounding_attribution_supervision_v1。已有目标拒绝覆盖，不自动重试。

## 资源与输出预算

900秒覆盖preflight及launcher+ML过程组，清理最多另4秒；4CPU affinity、4 intra-op/1 inter-op；8GiB每进程AS上限与整组RSS采样，后者不是hard aggregate cgroup限制。复用已审cfe9ab26…组清理核心，leader保留到所有组操作结束，最后wait4之后不再操作PGID。

至少512MiB可用空间才启动。core每次内存序列化后、创建文件前核48MiB累计预算；harness辅助含SOURCE_ADMISSION最多3MiB；最后LAUNCH_RESULT最多1MiB；四个监督receipt各最多1MiB；继承RLIMIT_FSIZE使两份日志各最多4MiB。总预算48+3+1+4+8=64MiB，结束核实际总量。源ZIP和旧输入不计入新输出；不落盘完整权重，不删partial来掩盖失败。

## 本地验证

HARNESS_LOCAL_VALIDATION.json/.txt记录9项门通过（unittest0.932s，外层1.700s）：固定历史点、系数不重求、SHA/F32 schema、module文件绑定、计数/恢复/控制区别、辅助预算、source先于隔离stdlib mock、真实本地子进程4MiB文件上限。核心作者另完成9项NumPy/mock检查；均非真实Torch或模型资格。

LOCAL_DEPLOYMENT_VALIDATION.json记录实际25成员解包与逐字核验、旧11源不变、重复目标拒绝、两份已审源码快照对应pin。没有在本地冒称再次核验远端安装；真实远端source gate尚待首次启动。AST检查和仓库just fmt已完成；fmt实际exit0，报告没有待格式化改动。
