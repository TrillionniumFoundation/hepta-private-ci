# Joint76：固定 hidden 下的条件 FP32 点积误差包围

版本：V1。状态：仅推导和源码准备；本稿未执行检查器、未读取或解码实际 F32 数组、未重算旧残差、未运行模型。固定来源是 hepta-private-ci 的 commit 5bc7574808480b593d7b2584a34b828c21eee427。这里的“条件”不能删去：源码能够核对数据和不等式，不能证明某个实际 Torch/BLAS/GPU kernel 满足下列运算合同。

## 1. 运算合同与单节点界

固定 n=128，输入 w,h 均为有限 binary32 的精确存储值。目标实数为 w·h。允许的求值图是每个 w_i h_i 仅出现一次的乘积／二叉加和树；也允许把乘法及其相邻加法合成一次全精度 IEEE binary32 FMA。无额外缩放、重复项、量化、TF32、低精度乘积或未说明的额外算术。图无 fanout。只影响节点数而不产生误差的精确中性零节点可从图中删去。

每个舍入采用 nearest（IEEE ties-to-even 满足它）。令 u=2^-24、η=2^-126。假设尚未发生 overflow 时，一个精确节点结果 x 的舍入或结果 FTZ 可写成

    fl(x)=(1+δ)x+e， |δ|≤u， |e|≤η。

normal 区域用相对界；gradual underflow 的绝对界远小于 η；若舍入结果为 subnormal 后被 FTZ 清零，则相应精确 x 的绝对值小于最小 normal 数 η，取 δ=0 即可。该 η 是有意宽松、统一的界，不是把 gradual underflow 的精确 ulp 称为 2^-126。

若硬件还 DAZ，则要求原始 w,h 中没有非零 subnormal。本稿在无 fanout 的树上把一次内部 subnormal 输入的 DAZ 清零推回它唯一的 producer 输出，等价为该 producer 采用 FTZ。故同一单节点模型仍成立。不满足原输入门时，本文含 DAZ 的统一合同不能确立；这不证明硬件失败。未知 kernel 的 DAZ/FTZ、归约结构及产品精度也不因读取权重而获证。

FMA 只在 exact product-plus-sum 之后舍入，合并节点不会增加每项经过的舍入次数或绝对误差节点数。任一原乘积到根经过至多 n 次舍入，误差节点至多 2n−1=255。

## 2. 任意合法树的误差证明

展开节点模型。每个原始实数乘积的系数是至多 n 个 (1+δ) 的乘积。由 nu<1，

    |Π(1+δ_j)−1| ≤ γ_n=nu/(1−nu)，
    |Π(1+δ_j)| ≤ 1/(1−nu)。

第一式可由将绝对乘积误差逐项展开并用二项系数不超过 n^j 得到；下侧 1−(1−u)^n≤nu 也被 γ_n 包住。每个加性 e 的祖先乘积系数同样不超过 1/(1−nu)。三角不等式于是给出

    |fl(w·h)−w·h|
      ≤ γ_n Σ_i |w_i h_i| + (2n−1)η/(1−nu)。

这是已明确的树类上的统一界，不是对任意数学等价代码或某个未审 kernel 的推测。n=128 时 nu=2^-17，

    γ_n=1/131071， (1−nu)^-1=131072/131071。

## 3. 精确公共整数单位

有限 F32 值 x 唯一写成 x=U_x·2^-149（±0 在实数上都取 U=0）。raw 位的符号 s、指数 E、fraction m 给出

    E=0： U=(-1)^s m；
    1≤E≤254： U=(-1)^s (2^23+m) 2^(E−1)；
    E=255：拒绝。

此处 |U|<2^277。取 S=Σ|U_w U_h|，则实数绝对乘积和为 S·2^-298。S<2^561。定义

    C1=255·131072·2^172，
    D=131071·2^298。

单个点积误差因此不超过 (S+C1)/D，因为 η·2^298=2^172。所有新计算只用 BigInt；没有 float 点估计、对数或自适应精度迭代。

我们同时核对更强的防溢出充分门：

    Σ|w_i h_i| + error_bound < 2^127，
    等价于 131072·S + C1 < 131071·2^425。

这里两项必须相加后过门，分别各小于 2^127 不足。此门可用“首个 overflow”反证解除循环：在首个假定 overflow 之前所有节点满足上述模型；该节点的精确未舍入值也被整个树的 S/(1−nu)+255η/(1−nu) 包住，严格小于 2^127，因此不能 overflow。FMA 的 exact product-plus-sum 也受这个保守绝对和界约束。门失败只说明本充分论证未确立，不能说实际发生 overflow。

## 4. 复用已封存的 228 个残差

当前候选是 joint76 的绝对存储行，不是旧 Y。固定 3 行 [0,2502,4797]，列顺序为旧32保护、原12 teacher、已曝光32校准。已完成存储审计给出整数 R_rc，单位 2^-298，含义是

    (w_candidate−w_parent)·h_c − d_rc = R_rc·2^-298。

保护列 d=0；teacher 的 d 是原 AFFINE_INPUT 中已冻结的 F64 十六进制数所表示的精确 dyadic 增量。新检查器只解析既有 signed-hex R，完全不重算该有符号点积、不求解、不执行 RNE。

分别计算两个新的绝对乘积和 S_parent、S_candidate。对两个实际存储 logit 的“精确实数差”（没有再插入一次浮点 subtraction）应用三角不等式：

    |(fl(w_candidate·h)−fl(w_parent·h))−d|
    ≤ N/D，

    N=131071|R|+S_parent+S_candidate+2C1。

因此保护充分门恰为 5000N≤D。对 3×64=192 个保护项分别检查；其余 3×12=36 项仅输出相对原 d 的 increment 误差界。不由这些36个界推断完整 teacher margin、outside logit、argmax 或 EOS。

若调用方用原生 FP32 subtraction 做比较，必须另加该 subtraction 的误差；本合同不把它当精确实数差。特别是一次 rounded subtraction 显示等于门槛，不足以证明精确存储值之差满足门槛。

## 5. 有限位宽、主要账本与失败含义

固定数据的有限 F32 解码给出 |U|<2^277；每项乘积<2^554，128项绝对和<2^561。既有 R 的接口准入上限为563 bits。由此 N<2^581，5000N<2^594；源码的1024-bit结果上限留有裕量。一次显式乘法若两个1024-bit准入操作数相乘，临时值最多2048 bits；在本固定公式的成功路径上，前述更紧的594-bit界直接适用。源码不把1024称为所有内部临时、字符串或 SHA 实现的统一上限。

一次完成的主要整数账本（设计计数，尚非实测）：

| 项目 | 固定数量 |
|---|---:|
| 五组有限 F32 字解码 | 10496 |
| 其中 hidden 字 | 9728 |
| parent / candidate 字 | 384 / 384 |
| 原 row_id int64 字 | 3 |
| 继承残差解析 | 228 |
| 新绝对乘积 | 58368 |
| 新绝对和累加 | 58368 |
| overflow 的 scale / add | 456 / 456 |
| residual 权重乘法 / bound 加法 | 228 / 684 |
| 保护阈值乘法 | 192 |
| 常量乘法 / shift | 2 / 3 |
| 合计显式主要算术 actions | 118757 |
| overflow / protection / maximum 比较 | 456 / 192 / 228 |

这不是全部机器操作：符号、位提取、BigInt 底层步骤、控制流、字符串、JSON、base64、SHA、复制、输出序列化均产生真实工作。源码另记 hash/json/base64/F32/残差尝试与返回，主要算术分别记录 attempted/admitted/returned/validated；主要算术 cap 为200000。固定数据维数使所有循环有界，不执行新的优化器、228个旧残差乘积和、RNE、模型或文件读取。

四份原 JSON、candidate bytes、完整 capsule、六段和全部83个段内行哈希共95次 SHA 核对，逻辑 hash 输入字节共273494；两次 base64 解码返回43544 bytes。这里不是物理 I/O 统计：输入由调用方传入，原 capsule 内重复 hash 的字节照计逻辑工作。旧 Y 的1536字节只作既有 capsule/段/行身份核验，数值解码为0。

普通输入或算术失败保留 caller-owned trace 后抛错；进程被杀、资源无法写回、JavaScript 外部恶意修改对象等不承诺完整回执。完成但存在原始非零 subnormal、防溢出充分门失败或任一保护充分门失败时，返回 not_established 和具体原因。它们都不是“实际 native 失败”的充分证据。源码不做重试或调大预算。

## 6. 与真实 native 验收的边界

数值门全通过最多给出条件结论：若 parent/candidate 对同一个 finite F32 hidden 确实使用本合同的全精度FP32树、输出语义与固定 words一致，那么192个指定坐标的 logit 实数差满足原1/5000门。

本稿没有证明 body 在两次 forward 间产生相同 hidden，也没有证明 outside 行或 outside native 分数不变，更没有资格认证 Torch kernel、TF32开关、FMA路径、bias、硬件模式、生成终止或全词表 argmax。合同是无 bias 的点积；有 bias 时另立并核对其运算路径，不能默默套用。本源码所有 native acceptance 字段始终 false，外部合同已验证字段也始终 false。

64个保护前缀均已曝光：旧32用于拟合，新增32现为校准/开发用途。这不是新的独立留出、不是总体概率保证，也不改变旧接受门。teacher只报已有36个增量的条件误差。这里不重新宣称理想最优、F32最优或历史权重识别。

原 R 和 teacher d 可用2^-298表示，是已绑定存储审计的既有精确事实；一般有限F64数不必在该网格上。此检查器不把“F64”本身当网格证明，沿用明确标为 residual_unit_power=-298 的原见证及固定输入/来源，不重新验证原132或228个有符号等式。

## 7. 来源与准备状态

实际来源：

- repository: TrillionniumFoundation/hepta-private-ci
- fixed commit: 5bc7574808480b593d7b2584a34b828c21eee427
- AFFINE_INPUT_V1.json: blob 2452d4ad33131196a4ec07ad93d9fdbd38faf1fa，86463 B，SHA256 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316。
- STORAGE_DIAGNOSTICS.private.json: blob 5336009ee2ca2d324c2ed7a5281f1ada19540294，51695 B，SHA256 e1acaaf4e9193d930f92e12e420e7fdd3242e1501168e1b609c7f1f3da8b0269。
- JOINT_ROWS_F32_LE.private.bin: blob e66bb318c231279335696674966b1319963d38e2，1536 B，SHA256 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。
- STORAGE_RECEIPT.json: blob 2c07f39d86bfa5623f370358d6bae63e29610991，4271 B，SHA256 7ca2dfebaa4e37a65b968540cedf535cdfac1a6b23ea8932d8e247bae9064bde。
- OUTER_RECEIPT.json: blob 7fc0d58576863b89b723451c7d7b916e993ac793，3505 B，SHA256 b1df00d747a8adb2ebe1bf89485bcb80cfb7878162608e318d35cb66f3b4a07b。

存储审计结果路径在 research/pft_stable_transport_20261230_9712/joint_schur_actual_v1/stored_f32_actual_v1r1/actual_local_v1/ 下，诊断、候选和 child receipt 在 child/。固定输入沿既有 affine archive 的原字节身份复用，source tree 9267f7e60450650bb3a4e84a39106d5bb7b65d3f。

本次准备只读取上述 JSON 的来源、schema、字段结构和既有记录，未把 base64/F32 或 R 转成新数值实例，未运行本文 checker。源码最终身份及未引用 tree 由随附 manifest 记录。SHA 用于固定来源/功能核验，不是一份新科学或 kernel 资格。

纯 V8 不提供此任务的 wait4 CPU/RSS；核心相应字段为 null。未来一次调用的 Date.now 差仅可报告为外层观察 wall，不能称CPU或完整进程成本。内存未受OS hardcap；有限字节、维数、主要工作和整数位数界独立报告。实际输入的门是否成立目前未知，不预写成功。
