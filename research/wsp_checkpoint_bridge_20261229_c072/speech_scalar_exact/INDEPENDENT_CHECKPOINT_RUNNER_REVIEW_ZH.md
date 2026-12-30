# 阶段 B：启动、输入绑定与完整执行器的独立只读源审

审查者：`/root/checkpoint_audit`。本次完整读取 `scalar_io.py`、`scalar_input.py`、`solve_train.py`、执行协议和请求；六个数学模块沿用先前已审的原字节。没有导入被审模块、执行公共 controls、读取原 raw binary/权重、求解 k 或运行模型。

## 结论及固定身份

当前未发现静态执行阻断。可以进入根的最终执行决定；本文件不替代实际资源检查、控制结果、科学结果或根授权。

| 对象 | bytes | SHA-256 |
|---|---:|---|
| PROTOCOL.declared.public.json | 5,185 | `fd61d6ed9462fde3ee845d58055e0d7bddb272dfcb8bd7a3d4846b3239343a16` |
| EXECUTION_REQUEST.declared.public.json | 5,247 | `e9af6538af54e0c84a331ad407d338ab69c6a248fba9ec16496d826b827f3460` |
| scalar_io.py | 5,137 | `3323985e5292bb1a6b6fd7b6861186f110683f38f5ce56f754ced53c3e153a67` |
| scalar_input.py | 7,034 | `23cb1c217c4ed13e045a6dee9755c6f2974c5790e2211d0705ee6b01ae2c1495` |
| solve_train.py | 10,662 | `ebb663bf5f34908dd629ef2a0c670f1fbc04cbfcc84392e353b49b2142e99124` |

本地独立重算请求中的 12 件暂存文件，共 125,526 字节，长度/SHA 全部相同。六数学模块仍等于准备清单 `255ebf40702d3a47c5d77944cb51c1ab86d9a090e3ef2983e2705f3251d12d53` 中的原版本；已有数学源审 `1927a1c05a81559eb1af95c6d7eecdc78e64ea70c946b83401aa9afa711b0c65` 仍适用。

## 1. Bootstrap 与加载顺序

实际请求仍为 configured rog、原 Python 3.12.3 路径，经 taskset 固定 CPU0，参数为 `-I -S -B`。入口核 isolated/no_site、版本、任务/协议/输出路径；先验证全部九份源的 SHA/长度，再按声明顺序从已读取字节 compile/exec。顺序使 scalar_io、arithmetic、bounds、moments、objective、search、controls、input 的依赖先存在。没有临时修改 sys.path、下载安装依赖或载入原模型包。

bootstrap 的字节核验和前后文件状态检查发生在模块执行前。随后输入声明、常数及自身协议加入完整 inventory；运行后重新核全部身份。Python audit hook 对所列网络、ctypes、子进程、pickle 找类与第三方模型/数值库 import 事件拒绝。这里是受审固定代码路径及 Python 事件的限制，不宣称能够拦截任意 native 系统调用；源本身没有此类执行路径。

## 2. 78 个身份与阶段 A 链

独立只读比较了输入声明与阶段 A 已封的公开结果及 Git 外下一阶段元数据合同：

- 50 个 original 文件的 bytes/SHA/version/mode 全部等于 A 的后置记录，含原 CURRENT、目标、源冻结、解释器及 launcher。
- 5 份 A 执行源，以及 A 的 RESULT/protocol/inputs 共 8 项。
- 四臂各一个 binary 和一个 manifest，共 8 项。

以上 66 项标签、路径唯一；加本阶段 9 源及 inputs/constants/protocol 三项，完整 inventory 为 78 个不重复路径。四臂 generation、checkpoint 摘要、每字段 pin、样本顺序及 normalized identities 与 A 的元数据合同完全一致。此审核只比较已保存的声明/身份，没有读取远端私有缓存内容。

执行器要求 A 全局 status 为 `COMPLETED_CAPTURE_ALL_A64_DOMAINS_PASS`，且 complete/matrix/domain/全前后身份门都为 true；另核四臂、32 predictor、四次 CURRENT load 和 878,892 有效坐标。它没有把早期 private manifest 的“全局后置检查待完成”状态当成单独准入。

## 3. 原样本、布局与精确归一化

每臂 loader 绑定原 RESULT 的 binary/manifest bytes、SHA 和文件名；再核 whole-binary、六字段 manifest、generation、checkpoint、source rows、normalized identities 和完整 contiguous LE 布局。长度固定为每包 2,655,360 字节，z 为 64×4096，目标为原 int16，lengths 为 64 个 u16，h 和两组 Yi 也逐字段校验。

`target_binary64_word` 根据 int16 的符号及 bit_length 构造 target/2^15 的精确 IEEE binary64 word，零为正零；端点 −32768 得 −1，最大正整数得小于 1 的正确值。原 int16/32768 在 F32 中精确可表，故该纯整数复核与 A 已检查的原 F32→F64 目标接线相容。所有目标 word 的 SHA 必须同时匹配原 normalized target/source；u16 长度转为原 int64 字节后也须匹配。没有从输出反推目标。

64 个有效长度均须为 1..4096，总和 219,723；固定 source rows 为四个 block 各前 16 行。padding 目标为零的检查、有效 z 的有限性/A64 和 Q48 舍入由已审数学模块逐坐标完成。image_y、speech_y 字段还绑定原 RESULT 的实际 Yi SHA。

## 4. 控制、矩和基线兼容门

28 项公共 controls 必须全部完成，才进行实际 load_arm 解码、逐样本矩与搜索。此前 inventory 为 SHA 已读过各原文件和缓存字节；不能表述为“controls 前从未读取 TRAIN 或权重字节”，但尚未解码原权重、构造模型或计算真实矩。

每臂 64 个样本的整数矩仅在内存构造、以摘要累积；每八行输出进度，原矩/目标/h/z 不公开。固定完整逐坐标预算与原掩码保留。随后新兼容门为

\[
\max_i\{|\widetilde Y_i(1)-Y_{i,\mathrm{machine}}|+E_Y\}\le 2\times10^{-12}.
\]

三角不等式保证它是捕获 z 实函数与原 native terminal Yi 的保守上界；比较由 Fraction 完成，没有用近似十进制误差冒充严格符号。该门没有宣称原 Linear 与精确实数点积完全相同。

目标与搜索仍是原已审 FixedSpeechObjective / solve_concave：四臂最多各 50 个搜索点，端点、严格导数区间与 10^−12 差距门不变。unresolved 不换精度、迭代次数、参数族或 seed。模型 forward/backward、参数编辑、隐式 U root 和 VAL/TEST 使用均不在本程序路径中。

## 5. 资源、失败与终态解释

请求为 1 GiB cgroup、单 CPU、CPU0、nice15，内 300 秒/外 360 秒。源码另设 AS=1 GiB、CPU soft/hard=330/345 秒、FSIZE=16 MiB、CORE=0，并从 `/proc/self/cgroup` 绑定实际 job cgroup 后核 memory.max、cpu.max、affinity 和 nice。输出目录和文件 create-only；public 总额 32 MiB、单件 16 MiB、512 事件上限、128 MiB 可用空间门均有实现。

入口的 bootstrap/resource/output 初始化错误发生在主 try 之前时，可能没有 RESULT；必须保留原 H stderr/终态。进入主 try 后的普通异常和 TimeoutError 保留已有 progress/arms，随后尝试全 inventory 后置核查。结果写出本身失败时同样不能伪造成功或重跑补结果。

**下游必须读取最终 status、all_four_resolved、全前后身份门及真实 exit code。** `execution_completed` 在四臂循环完成后设置，若后置核查失败该字段仍可能为 true，但 status 会为 FAILED_RETAINED 且 exit 1；它单独不构成成功。四臂完整但有未解决搜索返回 exit 2/COMPLETED_WITH_UNRESOLVED_ARMS；只有完整且四臂 resolved 返回 exit 0/COMPLETED_ALL_FOUR_GLOBAL_GAPS。

原执行回执应保留 nonce 于 Git 外、公开其完整原件承诺及去敏终态。普通导数/值区间只对固定捕获 z 的实函数有效，不能替代阶段 C 实际缩放 W/b、原 Predictor 回放、梯度对照或字节恢复。本次源审没有执行上述任何科学内容。
