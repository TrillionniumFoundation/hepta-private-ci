# 当前 H / sequential48 / 全有限 F32 R4 误差界独立静态复核

审阅日期：2026-12-20。审阅者：HIA 集成子代理。结论：在文稿明确限定的保存 H、固定 BP4 Belief、逐字固定 terminal、原 R4 头参数球以及 qualified HIA sequential48+bias 算术合同内，推导与一次有理数检查程序的核心计算一致，未发现阻止这次有限检查的问题。这里是源码与数学静审，尚未产生新的数值检查结果。

## 读取与身份

完整阅读 METHOD_ZH.md（6687 B，SHA256 68cbfcfe080f419907e68eaaeedc7199b1b14b0238bebd40ed5cab55604424d8）、qualify_bound.py（9501 B，9f3a214abba9ba47eba1ea30f9810048970c02d3a22d2313e1189722702f58d1）及 launch_once.py（1287 B，2f25c8b7e7fa252f315d0c2a362d9e0659b86adeb1fcafaa69f36cb038539dce）。

PROTOCOL_FROZEN.json 为 10563 B，SHA256 3cd7578a00b48f6c701abd1cc8a999cf3f406772ff47cf4ac8f85c7d9883f726。对其列出的全部 31 输入、共 1,542,512 B 做了完整长度和 SHA 核验；全部相符。这一操作只核字节身份，没有解释 H/R 数据为数值或重算任何支持比较。

另外完整阅读了原 sequential48 生成器（9020 B，b3da970b5bffe42adc625f6ec256ee5a87cb0fc0e738d76b916a6bc4626ed29b）、FP backend patch（8706 B，cfa8a909bbe0a331f8110ea9d66451560bde84261cebfc63b7a6a01ddbd85786）和前次 fixed99 方法稿（7146 B，05872e54fd39319ff7c9d0d5523b9960a54f1eaab0a51f59fde124fa987c2cda）。读取了前次固定结果的精确 M/W_Q/T0/U/rho²/||n||²字段，以及原 141 次资格与指令清单回执。没有重新建立 99 个法向量或重新求其分离式。

## 1. 97 次舍入与传播深度

原生成器的 sequential_head_dot48 确实从正零开始，逐 k 执行独立 RN64 乘法和独立 RN64 累加，循环 48 次，最后再加一次精确拓宽的 F32 bias。因此最多 48+48+1=97 次可能舍入；没有 FMA 合并，也没有重新关联求和的假设。

最早的一项原始乘积，最多经历自身乘法、48 次累加和末尾 bias 加法，共 50 个 (1+delta) 因子。最早的 additive error 是第一次乘法后的误差，其后最多经历 48 次累加和 bias 加法，共 49 个因子。其他项的链更短。第一次零加乘积实际上可精确，但把它也计为舍入只会放宽上界。

对 n*u<1，(1+u)^n <= 1/(1-n*u)。原始项各自系数相对 1 的偏离可用 gamma100 覆盖；最多 97 个 additive error 各由不超过 49 个因子放大，100*eta/(1-100*u) 进一步保守覆盖。因此

|Q_HIA - (sum x_k*h_k + b)| <= gamma100*S + 100*eta/(1-100*u)

成立。这里的 100 同时大于 50、49、97，不需要从当前样本误差拟合。

## 2. 下溢与溢出的前提

eta=2^-1075 是 binary64 最小正 subnormal 的一半。在无溢出的 RN ties-to-even 下，可将正常区域误差写成相对项 |delta|<=2^-53，subnormal 区域写成绝对项 |e|<=eta。该混合不等式包括取消、小于最小 subnormal 的乘积、正负零，不遗漏“相对误差模型在零附近失效”的情形。

有限 F32 的绝对值严格小于 2^128，保存隐藏分量满足 |h|<=1；每项精确乘积小于 2^128。49 项绝对量加上最多 100 层的上述保守放大仍远小于 2^137，因而远离 F64 的溢出区。此粗界不依赖当前 R 的大小，也不依赖 R4 约束，所以可先合法应用单步无溢出模型，再用 R4 得到更紧 S_max。

原 backend patch 使用独立 SSE2 add/mul/cvtss2sd，每项显式安装 MXCSR 0x1f80 并恢复原值；固定的是 RNE、gradual underflow、异常屏蔽的原语语义。已有资格回执是保留的实现证据，不能被解释成对所有编译器行为的形式化 refinement 证明。文稿已保留该边界。

## 3. R4 到统一 S_max 的外放宽

完整 196 头到原 R 的欧氏距离 <=4，直接蕴含每一 Q 坐标偏差 <=4。三个 Q 行各有 48 权重及 1 bias。以全部 147 个原始 Q 坐标的最大绝对值 m 为共同上界，且 bias 的输入为精确 1，有

S(x,h) <= sum(|r_jk|+4) <= 49*(m+4)。

这是对原球的外放宽，忽略已固定 Belief 消耗的部分半径会使上界更大，不会产生误排除。99 分离式仍使用前次更紧的 remaining_Q_radius_squared，二者并不矛盾：误差界在更大外域成立，支持函数在真实剩余球上应用。

## 4. Worker 中 R 的前三行 147 词

reference() 严格要求完整 R 为 17,592 B，四个 tensor 名、F32 dtype、形状与 offsets 必须完全匹配原布局，数据区为 17,296 B。network.w2 从 offset 16512 读 192 个 u32，network.b2 从 17280 读 4 个 u32；选择前三行各 48 词，再拼对应 b[j]，共 147 词。没有误选第四行 Belief，也没有漏偏置。

f32() 对 subnormal 用 fraction/2^149，对 normal 用 (2^23+fraction)*2^(exponent-150)，再应用 sign；这是精确有理解释。所有指数255被拒绝。最大值与全部极值来源从该147词序列计算，输出 row/coordinate/bias 标志与原词摘要；没有普通浮点 round、点积、sigmoid 或 candidate 生成。

H 的位域检查 magnitude<=0x3ff0000000000000 同时排除 NaN/Inf 和 |h|>1，允许正负零。它检查完整 109,824 个保存 H 字；原 kernel 的 bias 输入必须为精确 +1，数学稿中补 bias=1 与原生成器一致。50 个 terminal 输入只检查固定范围和 STOP +0，不需要假设两个 terminal 反对称，因其在此合同中是原字复制常数。

## 5. 两个精确分离检查

原 fixed99 方法给出非负乘子的组合，必要的弱比较由严格 argmax 要求外放宽而来。每个 Q 动作误差最多 epsilon_Q，故组合误差为 W_Q*epsilon_Q；逐字复制的 STOP/terminal 在这个保存状态算术合同中 epsilon_T=0。

Worker 以 Fraction 计算 u、eta、denominator、gamma、S_max、relative/underflow 项和 epsilon。它核 gamma=100/(2^53-100)，读取前次 reduced rational 并检查 M=T0-U、U>=0、U²>=rho²||n||²、rho²>0、||n||²>=0。

第一条件 M-W_Q*epsilon>0 是充分的严格分离。第二条件 nu=T0-W_Q*epsilon>0 且 nu²>rho²||n||²，不使用浮点 sqrt。第一条件由 U 上界推出第二条件；一般数据上第二条件可能更强，所以程序要求两项布尔值相等只是本次固定数据的额外一致性门，不能推广成二者在所有输入上逻辑等价。当前稿称“独立一致性检查”，没有用失败推出可行；若以后报告这些比较，应继续保持这个措辞。

所有算术在旧结果和新统一误差界上进行，未重新选择 lambda、重算99个比较或调用 solver。margin_pass 和 square_pass 都真时才输出目标合同被排除；任一 false 不得被转述为存在候选。

## 6. 实现与结论范围

原 native head 的单批 ABI 上限是 2048 行。这不妨碍本证明排除完整 2288 指定动作合同：只需其中原99条、98状态的必要条件，而误差界按单状态成立。这里没有声称一个新增 native 调用接受2288行，也没有进行新的批次执行。

结论仅涉及固定保存 H、固定 BP4 Belief/terminal、原 R4 球和指定目标在明确 sequential48+bias 算术下的组合。它不覆盖当前 OpenBLAS 的全候选运算树、不覆盖重新计算 H 的完整 Actor、不覆盖更改 Belief/body/terminal 结构，也不是 NDU 全局最优或生产采用证明。

Launcher 的 5/6 秒 CPU、15 秒 alarm、256 MiB AS、单核/nice15 与 worker 自检一致。audit hook 拒绝 socket、ctypes、subprocess/fork/exec 及科学模型模块导入；本任务只做文件读取和 Fraction/位解析，未见调用原 ELF 或其他模型的路径。

## 本次审阅工作量

本次仅阅读源码、理论与既有结果字段，并核验冻结输入字节。新 numerical bound 求值、H/R 数值扫描、99 重建、模型/head/sigmoid/Actor/DP/LP、native/compile/training/weight 编辑全部为 0。新数据检查是否通过须以 root 随后唯一授权执行的真实终态和结果为准。
