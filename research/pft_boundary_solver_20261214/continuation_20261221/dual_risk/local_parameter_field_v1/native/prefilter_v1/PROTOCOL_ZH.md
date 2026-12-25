# 独立 logits-only HIA 预筛原型：合成验证协议

## 范围与固定身份

本目录只新增 Python 接入层、合成检查及计时，不改 field.py、FIELD 或已完成 actual 源，不读取真实 33/304 行 hidden、候选 NPZ、语料、第三批或新样本。模型调用和拟合均为零。使用既有合格单对机器码，不重新编译，不把 Python 循环声称为原生 batch。

- 冻结 field.py SHA256：38b235a5dff9c8620a5af6628eefca4f4d75f0804d9739264a3be58a6c6efa91。
- 既有 ELF SHA256：e0b84235a517a42c8659c9cc20e36d6a92b4d48446c495a056d241bb5e1bb001，13760 字节。
- 原 Hepta 编译 pin：5d680b82367d77337b17fabf0f61dec6d2edb057；源和原资格回执见上一级。
- ABI：两个只读 pointer/uint64-length 对及 int64 阈值，uint64 返回；每个缓冲区必须恰好 256 字节，128 个 little-endian int16。返回 0 是 D≥T，1 是 D<T，2 及高字错误码一律回退。

SOURCE_MANIFEST 绑定本目录源与此协议。运行前核对清单 SHA、所有源、原 field.py 和原 ELF；ELF 从已校验字节载入 sealed memfd。缺失、错误或不支持的 native profile 不能产生快返。正式合成检查要求实际加载该机器码，不能以禁用预筛代替通过。

## 数值与接口合同

真实类名为 LocalParameterField。原 apply 的零激活分支直接返回 np.asarray(parent_logits) 的同一数组；原型保留该别名行为，不制造副本。新增入口只返回 logits，不伪造原 info/distances2。仍需完整观测的调用继续使用原 apply。

允许 1..33 个 128 维单元、1..64 行 F32 hidden；小于 33 个单元仅用于小型合成边界核对。其他形状、F64 hidden、非有限、父 logits/标签非法、量化越界、native 错误和不确定支持一律执行原 apply，保留其结果与异常。原型仅在单线程调用且参数无并发写入的合同下使用；每次调用核对五个字段的 dtype/shape/原始字节身份，顺序参数变化会使旧缓存失效。这个原型不替代分布式版本一致性协议。

网格仅由传入训练中心及保护行决定：选最小二进制步长 s=2^k，使最大绝对训练/保护坐标≤32766s。nearest-even 到 int16，无截断/饱和；越界只回退。中心须为 F32 可精确提升值，norms 须等于原 F64 公式，半径/系数须满足原有限性合同。

令 u=2^-53、γ=132u/(1−132u)，以精确有理数求 n=ceil sqrt(r²/((1−γ)s²))，T=(n+12)²，并保守截到 MAX_DISTANCE²+1。只有每行全部单元 D≥T 才快返。差量化误差≤sqrt(128)s<12s；在原 F64 算术合同下，这足以排除 strict 内部门。距离 D≤549739036800，不会 int64 溢出。运行时检查 nearest F64 rounding 和 F32 最小 subnormal 的精确提升。

原 np.where 仍会求其未选中的浮点表达式。为避免快返掩盖其溢出异常，准备阶段另保守限制最大量化盒内的 256(65536s)²/min(r²)≤2^500；不满足则禁用快返。这是数值语义保护，不改变模型阈值。源、field 参数或数学前提改变时不能沿用旧结论。

## 固定功能检查与性能比较

功能检查对比未改 field.py 的实际 F64 实现，包含原生极端 int16/tie/负阈值/ABI 拒绝、F32 半径内外相邻点、保守整数阈值等号、nearest-even ties 与精确误差、量化越界、最大 F32/subnormal、NaN/父 logits 错误、native 状态/异常回退、错误 ELF、参数变化、未知舍入前提、空/65 行/F64 输入、非 F32 中心、inactive 表达式溢出、阈值截取、重叠支持以及固定 seed 20261221 的 64 个随机/径向边界比较。保持父数组字节与零激活别名。

仅在全部功能检查通过后计时。固定 seed 20261221；合成 33 个 unit-axis 中心、半径平方 0.125、系数 2、16 行常数 5 保护向量；logits 为 64 列随机 F32。批次 1、8、64；模式为全部门外，以及第一行第一单元要求 F64。每种模式双方先各一次 warmup，再 3 轮、每轮各 10 次；轮间交替次序。记录每次平均耗时的 3 个样本、中位数及比值，不调批次、起点或输入以改善结果。

参考成本包含原 apply 的完整观测构造，再取 logits；原型总成本包含参数身份、输入检查、量化、字节打包、所有单对 FFI、分支与原 F64 回退。native_wall 包含每对 buffer 创建和 FFI，不称纯机器码执行时间。单对原生真实调用数与注入错误单独区分；预热计入总计数，公开计时明确排除预热。比较不含模型、真实全词表尺寸或训练，因此不能据此声称端到端训练提速。

## 环境、限额与留痕

ROG 既有 venv：Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0。该子进程 OMP/OPENBLAS/MKL 均为 1，threadpool 回读均须为 1；不改其他任务或系统限制，不安装包。内部总预算 60 秒，外层 H timeout 90 秒。结果目录必须新建，不覆盖旧结果；任何失败写 FUNCTIONAL_LOG/FAILURE/统一 RESULTS，若外层被强杀则保留 H 终态与已写材料，不自动重跑未知身份。

独立功能入口为 test_prefilter.py；完整固定协议入口为 run_checks.py。两者参数均为 --field-source 与 --native-artifact；完整入口还要求 --expected-source-manifest-sha256 和新 --output。源与协议先绑定清单，全部执行结果在后续报告中注明同一来源。不得在本协议内读取真实模型或进一步选择候选。
