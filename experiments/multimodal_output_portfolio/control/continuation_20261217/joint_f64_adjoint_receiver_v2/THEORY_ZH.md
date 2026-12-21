# F32 前向 / F64 伴随 v2 的独立数据接收

## 1. 本包接收什么

本包是一次固定已完成作业的数据接收器。输入是新作业 `1a2982e7dd8-d253-3311` 的真实 37 件产物、原生 `exit.json`、105 件已冻结科学输入，以及原 v1 完整失败的接收记录。接收器只用 Python 标准库；不导入 producer、Torch、模型、codec 或独立 JVP，不重新生成任何梯度、前向、候选或隐式根。

原完整接收器源码为 Git `09c14c6b0f19c9d30f2b1308a623eb8649ff98be`，实际数据回执为 Git `32722d460ce411e578d3f9c0005643994b941749`。旧接收已读全部 58,365,696 B 前向二进制；旧科学结果仍是完整菜单 exit 1、13 个方向比较失败。本包保留这 13 行完整值与原件 pin，不把其改变为成功。

v2 的科学源码/菜单由 DELIVERY `d6ed97759db139105eb40ca96b2e255d02ca3218` 冻结。新 RESULT 与 manifest 分别为 `a24deef657af4a6a03943042fd3a7286a2b099b5`、`8be8bd86c4dab318c25c9b474fb03376e4c105e0`。其中“通过”是生产者原声明；本包绑定这些真实字节，但不会在执行前写自己的通过结果。

## 2. 三种证据强度

### 2.1 完整字节与固定原前向

重新读取全部 16 个 FORWARD.bin，各 3,647,856 B，总 58,365,696 B。每个容器的 SHA 与原 v1 manifest 对应项比较，同时逐段核 3,392 个片段的 offset、shape、dtype、长度、SHA 与有限数条件。14,580,704 个 F32/F64 词全部扫描；1,216 个原 head 承诺与 288 个原 state/policy 承诺逐项绑定八份固定 ZIP 中的 TREE.json。

这证明收到的保存前向与固定原件相同的范围，不凭散列推断未保存的梯度值。前向二进制 identity 的 16 行重新组成并与 v2 RESULT 全表比较；不使用数值容差替代字节相等。每个 context 的 quality/objective 容器也必须逐字散列相同。

新增 144 个 policy primal 记录的 pre-tanh 与 softmax 原词分别绑定已有容器片段；保存的 F32 tanh 与 F64 slope 只核有限范围、长度、canonical alias 一致性以及双图一致性。720 个 slope 词包括物理 alias 重复，不能冒充 720 次 tanh 调用。生产者固定的 640 次 native F64 slope 计算仍是来源计数，不在接收器重算 tanh。

### 2.2 保存数值关系的独立检查

216 个方向与 960 个 actor 行，按原标签、顺序和原公式重新计算
`abs(native-independent) <= 2^-32 + 2^-10*max(abs(native),abs(independent))`。
逐项复核误差、门槛和 passed，保留全部失败行。这个浮点一致性门保持原样，并非严格舍入误差定理。

24 个原 value 比较使用 Fraction 重算原 `2^-40*(1+maxabs)` 门；mean/NDU 的原区间来自固定 half assessment，不重新求根。resource 的原期望使用每 context 73 个保存叶概率和原深度费用，固定 584 个有理乘积。终值费用的原定义不变，不另扣一次 fee。

96 个完整参数 VJP 的声明均核 16 块名称、shape、source、保护标志与 SHA 格式。每个 VJP 保存的 policy_b 五个 F64 词完整接收，与该块 SHA 相等，并独立检查其五个 F32 导出词。前九个角色的保存投影再与方向行链接，共 72 个 policy_b 差投影。

### 2.3 尚未独立重证的内容

其余 15 个梯度块只保存 SHA，没有完整数组，故不能从本接收器得出其逐词梯度已重算。channel/alias 对全 827,123 词的检查是生产者已保存摘要；本包核其结构、参与总结果的逻辑和原来源，但不凭摘要重造全数组。节点反传诊断最多 768 条，每条两组五个 F64 cotangent，核 call、canonical 节点、有限词和唯一访问，不重新执行反传公式或上游 VJP。

因此数据接收正常、有限菜单数值通过、完整数学梯度证明、真实质量可行、全局 NDU 训练成功是不同结论。当前 half checkpoint 仍为 79/96，thetaF 仍为 null。本包不产生 checkpoint，也不开始训练臂。

## 3. 480 个导出词的整数 RNE 参考

设有限 binary64 的 sign 为 s，指数域为 e，fraction 为 f。e=2047 先拒绝。若 e>0，令 M=2^52+f、p=e-1023-52；若 e=0，令 M=f、p=-1074。其精确绝对值为 M·2^p。M=0 时先直接返回原 sign 对应的正零或负零，不能进入 bit_length-1。

对非负整数 M 的二进制缩放，辅助函数只用整数商与余数：

- shift>=0 时左移，结果精确。
- shift<0 时令 d=-shift、q=M//2^d、r=M-q·2^d。r 大于半格时进位；正好半格时仅在 q 为奇数时进位。这正是最近、平局向偶数。

令 k=bit_length(M)-1+p。若 k<-126，直接在 binary32 次正规格 2^-149 上舍入，得到 S=RNE(M·2^(p+149))。由该分支取值范围，0<=S<=2^23。S=0 保留原 sign；S=2^23 正好编码为最小正规数，而不是无效 fraction。

若 k>=-126，舍入到 24 位有效数：
S=RNE(M·2^(p-k+23))，且 2^23<=S<=2^24。S=2^24 时归一为 S/2 并令 k 加一。进位后 k>127 时显式返回 overflow；不能把它饱和为最大有限数。其余情形编码 exponent=k+127、fraction=S-2^23，最后加 sign。负数仍先对正 M 做同一商余数操作，故对称舍入、负零、最小 normal 和最大指数进位边界均有明确处理。

F64 有限指数范围保证本实现所有 shift 均在固定 ±2048 界内。接收器不调用 Torch、不用宿主 float32 cast 作参考，因此独立于原 `policy.to(torch.float32)` 导出路径。原导出若有任一 overflow，必须保存 `F32_export_available=false`、无伪造 F32 正文和规定原因；不以该导出替代 F64 主比较。若可导出，则 20 个字节逐字比较，包括正负零，并复核非零到零的索引。这里只证导出关系，不证明导出后小差值必保持原梯度门。

## 4. 正常、完整不匹配与接收失败

科学 v2 的完整结果允许两种状态：固定菜单通过时 exit 0，完整数值不匹配时 exit 1。接收器从所有保存行重建 verdict，与 RESULT、RUNTIME、manifest、真实 terminal 交叉核对。数据完整但科学不匹配时，接收器可以 exit 0，且明确 `scientific_functional_passed=false`、`accepted_as_complete_mismatch=true`；这不改变科学结果。

只要任何输入身份、数值关系、原件一致性或完整菜单接收失败，`accepted_complete` 保持 false，接收器 exit 1，保留原异常与已存在输出。没有完整科学菜单的前缀不进入本完整接收合同；硬杀或出版未闭合也不得靠合成缺失记录补成正常。

本次实际终态是 Git `338aa126f764756b2534ca396eddb1a7fda4e9a1` 的 502 B 原生 exit.json。它含 job_id、launch_nonce、exit_code、output_complete、output_durable、terminal_publication_protocol、取消/超时状态和完整日志计数。本包直接读取此实际 schema，没有为它捏造 PROCESS_STATUS 中的 state/audit/automatic_retry 等不存在字段。初稿对 734 B 其它状态文件的假定保留为历史，最小两 hunk 更改仅修正终态准入；数学菜单没有变化。

## 5. 资源、出版与可重复读取

原接收器真实耗时为 CPU 3.274159 s、wall 4.136714048683643 s，已读 99,348,385 B。新固定输入使正常文件读取为 251 次、99,878,764 B，再加 stdin 的 56,750 B，总量 99,935,514 B。此统计来自冻结文件长度；不是本接收器的实际性能结果。

本包继续使用 128 MiB 读取帽、25/26 s CPU RLIMIT 与 45 s 外层墙钟，内部将工作限定为 20 CPU/35 wall，出版累计限定为 24 CPU/43 wall。43 s real-time alarm 覆盖整个源码运行；内外上限均为有限失败出口，不承诺一定完成。105 个原输入完整 SHA 两遍；37 个新产物完整读一遍并核读前后文件身份，每个单文件不超过 8 MiB。

输出为 RESULT.json 和 MANIFEST.json，各不超过 1 MiB、合计不超过 2 MiB。相比原 256 KiB 输出帽的增加只用于容纳完整诊断和可能的完整失败列表，不增加任何科学 case。工作读取帽仅在进入出版后不再重复阻断出版；CPU、wall、单文件与总文件数上限仍有效。早期 stdin/schema/新输出目录准入失败可能尚无 RESULT，须保留外部原终态与日志；不能把缺失输出归一为通过。

## 6. 实现与未闭合列表

已实现并静态冻结：新接收源码、完整旧新差分、原生终态两 hunk 小差分、实际 INPUT、固定菜单、资源合同与入口参数。作者只做文本/JSON/字节/哈希准备和 immutable Git create/full-fetch，没有 import/AST/compile 或执行接收器。

由 ROOT 尚待执行并接收：独占新目录 staging、真实一次 receiver、完整两件输出和外部终态。完整 VJP 的重新计算、未保存 15 个梯度块逐字关系、全训练/推理目标、79/96 的剩余质量约束与 thetaF 仍不由本包解决。
