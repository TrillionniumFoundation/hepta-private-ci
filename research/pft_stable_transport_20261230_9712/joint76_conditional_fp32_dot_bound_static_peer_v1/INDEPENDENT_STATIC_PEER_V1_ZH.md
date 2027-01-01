# Joint76 条件 FP32 点积界：独立静态审阅 V1

## 结论与审阅范围

已全文阅读冻结树 e021588464251f709ecc317f355f6e5aac762e8c 的四件原文；核心 27,766 B、556 行，SHA256 b00f99e0fc8da4a56aa3d1614153918bebdc377f7ccb964c3d99d08d7b090ae6。在明确的 FP32 运算合同和原始证据来源范围内，没有发现必须修订的数学、接口、整数运算或失败记录阻断。

这是静态 peer，不是数值通过记录。未编译或调用该 factory/check，未解码 capsule/candidate base64 或 F32，未把旧残差转成 BigInt，未重做点积、RNE、solver、NPZ、模型或旧资格。额外进行了 96 项原 JSON 结构、字符串身份和静态计数核对；它们全部通过，不能当作该 checker 已经执行。

## 1. 固定对象及真实来源衔接

固定 repository 为 TrillionniumFoundation/hepta-private-ci。四件源码的完整 bytes/SHA、blob 和输入来源保存在配套身份文件。实际数据来源提交为 5bc7574808480b593d7b2584a34b828c21eee427，不能与本次未引用源码树混同。

核心 lines 274–310 的来源门与真实原件相符：AFFINE_INPUT 的 dimensions/head rows/checkpoint/head metadata；STORAGE_DIAGNOSTICS 的 3×128、76 列顺序、canonical signed hex、residual_unit_power=-298；child receipt 的完成状态、无错误、source before/after 和 input context；outer 的单次启动、exit0、终态已观察、unknown=false，以及 child receipt/output 身份。原数据源全文 SHA 固定后才 JSON.parse，因此本接口没有把一般未固定 JSON 的重复键或属性顺序当成可替换输入。

专门核对了 same() 使用 JSON.stringify 的顺序敏感性：当前 parent metadata、source before/after、input identities、outer outputs 的顺序均与实际来源一致，不存在必然误拒绝。

capsuleViews() 的六段 offset/bytes/dtype/shape/NPZ/NPY 接线完整，旧 rows 段仅做身份 hash，不能成为当前候选。83 个行 hash 记录的总数为 12+32+3+3+1+32；int64 row_ids 的一项 hash 覆盖整段三个值，随后另有三个整数值门，不是漏掉两个 row id。原44条顺序是 protect 77..108、teacher 65..76；新增32是 parent_new32 1..32，角色必须是已曝光开发/校准。原 wanted_delta_f64 仅核 12×3 字符串结构和固定输入身份；本轮不重算36个 dyadic RHS。

本 peer 读取了四份原 JSON 的完整文本与 schema，但没有读取新的 checkpoint、解码候选二进制或重做原审计。候选 1536 B 的实际 payload SHA 仍留给唯一 checker 调用核验；配套记录不会把只有声明 hash 写成新的独立 payload 验证。

## 2. 浮点合同与误差式

令 n=128、u=2^-24、η=2^-126。合同限定每个原乘积一次、无 fanout 的乘积/二叉加和树，允许正确舍入的全精度 F32 FMA 融合相邻乘加，不允许额外缩放、TF32、量化、重复项或隐藏算术。

在尚无 overflow 的节点，fl(x)=(1+δ)x+e、|δ|≤u、|e|≤η 成立。η 是统一保守绝对项：normal 使用相对误差；gradual underflow 更小；若 RN 结果为 subnormal 并被 FTZ 清零，精确 x 的绝对值小于 η。它不是把 subnormal ulp 错写成 η。

允许 DAZ 的前提真实出现在源码中：所有原 parent/candidate/hidden 输入没有非零 subnormal。内部 subnormal 只有一个使用者时，可把其 DAZ 清零归到唯一 producer 的 FTZ；有原始 subnormal、fanout 或未知额外转换时，不能沿此证明。源码先统计并完成计算，最后将非零计数列为 not_established 原因，没有默默认作 native 已失败或已通过。

128 个乘积的二叉树至多255个误差节点，每条原乘积到根至多128次舍入。FMA 相当于省去单独产品舍入，不增加这个上界。逐节点展开和三角不等式给出

  |computed_dot−exact_dot| ≤ γ₁₂₈ Σ|wᵢhᵢ| + 255η/(1−128u)，
  γ₁₂₈ = 1/131071，(1−128u)^−1=131072/131071。

公式不依赖乘积符号、不要求随机独立误差，也不要求特定平衡归约。它仍不能涵盖未验证的任意 Torch/BLAS kernel。

## 3. 精确整数单位与首个 overflow

f32Rows() 在 lines 232–257 从 little-endian raw word 取得 sign/E/M，E255立即拒绝；E0 为 ±M，其他为 ±(2^23+M)·2^(E−1)，全部作为2^-149整数单位。符号零在实数上均为0，原正/负零计数另存。位操作先 >>>0，之后没有以浮点转换代替位精确恢复。最大有限字的整数幅严格小于2^277。

S=Σ|U_w U_h| 的单位是2^-298；η在该单位下为2^172。源码常量

  C₁=255·131072·2^172，D=131071·2^298

因而单 dot 的误差为 (S+C₁)/D。两份单 dot 的防 overflow 门为

  131072 S+C₁ < 131071·2^425。

这等价于 S·2^-298+error<2^127，确实把绝对和与误差相加，而非分别比较。若假定首个 overflow，之前节点均可展开，当前精确未舍入值由同一全树绝对上界控制；严格小于2^127不可能 overflow。因此证明没有以“已无 overflow”为循环前提。使用2^127而非最大有限值是更保守的充分门；失败不意味着实际 overflow。

## 4. 继承残差与192保护门

R 只能来自已固定的 STORAGE_DIAGNOSTICS，canonical signed hex、最多563 bits，3×76。check 不重做其228个有符号点积，也不重新证明旧理想解。它继承的准确含义为

  (w_candidate−w_parent)·h−d = R·2^-298。

一般 F64 不必属于这个网格；本接口依赖已封存的 -298 见证与原固定 wanted_delta 身份，不能把一般 F64 标签当充分证明。

分别新算 S_parent、S_candidate 后，两份实际存储 logit 的精确实数差相对 d 的误差分子为

  N=131071|R|+S_parent+S_candidate+2C₁。

代码 lines 450–457 与此完全一致。保护列为0..31和44..75，所以恰3×64=192项；门5000N≤D，teacher12列仅输出36个 increment 界。protection_matrix_order 是 old32后exposed32，与压缩后的64列 bool矩阵一致。

这里是两个已存 F32 数的精确实数差；若调用方另作一次 F32 subtraction，必须另加其误差。没有从这36个 teacher 增量界推到完整词表 margin、outside、EOS 或 argmax。源码相关 native 字段全部 false，外部合同字段明确为所需条件而非已验证事实。

## 5. 数值边界、主要工作与留存

| 项目 | 从循环与字面公式独立计数 |
|---|---:|
| F32字：parent/candidate/76 hidden | 10496 |
| 继承 R 字符串 | 228 |
| 新绝对乘积 | 58368 |
| 新绝对和累加 | 58368 |
| overflow scale/add | 各456 |
| residual weight / bound add | 228 / 684 |
| protection threshold | 192 |
| constants multiply/shift | 2 / 3 |
| 主要算术总数 | 118757 |
| overflow/protection/maximum 比较 | 456 / 192 / 228 |
| SHA次数 / 逻辑 hash bytes | 95 / 273494 |
| base64返回 bytes | 43544 |

主要数可写为228×128×4 + 228×4 + 228×4 + 192 + 5 =118757。比较、符号/位操作、JSON、UTF8、SHA、base64、复制和 BigInt 内部算法不在此主要计数中；不能把118757当全部机器指令或 CPU 成本。SHA字节包含重复 capsule/段/行身份核对，不是物理传输字节。旧Y数值解码、旧残差重算、RNE、solver/model/NPZ/file_reads均保持0。

|U|<2^277 给出 S<2^561；R准入563bits使 N<2^581、5000N<2^594。结果1024bit与200000主要动作cap有充分余量。一般两个准入1024bit操作数的乘积临时可达2048bits，源码与理论没有把结果cap冒称所有内部内存cap。

packet五个固定string合计147982字符，小于150000。四份JSON完整SHA后parse；canonical base64同时验证长度、padding位置及unused bits；实际candidate二进制hash仍在解码后验证。有限循环、固定数组维数和有界BigInt限制计算规模，但不是 OS hard memory/time 限额。

arith先记录attempted/admitted，再记录returned和位数门validated；普通异常留caller-owned trace后抛出。最终返回前对完整{result,trace}序列化并核262144B cap；cap失败进入catch，把returned/validated复位为0、保留phase/error，不伪写成功。空trace前置失败、进程被杀、资源无法写回及恶意外部getter/Proxy不在完整回执保证范围；协议已限定可信普通对象。

本 peer 没有实测95次hash、118757动作、输入数值门或输出大小；它们是代码的静态预算。CPU/RSS为null，V8无wait4/OS限额；未来Date.now只能称观察墙钟。Root保留唯一实际调用权，失败不自动扩大cap或重跑。

## 6. 准入意见

可以在保持这四件原字节及五份固定输入、记录完整结果/trace的条件下，交Root决定一次实例化。不要求修改本版或新增旧suite重跑。实际是否 conditional_sufficient_bounds_established 仍未知。

即使本次条件界全部成立，仍缺真实 kernel 合同、相同 hidden、outside 行/输出和完整 native 生成验证。64保护均为已曝光开发数据，不能改称新留出、全球知识保持或总体概率保证。
