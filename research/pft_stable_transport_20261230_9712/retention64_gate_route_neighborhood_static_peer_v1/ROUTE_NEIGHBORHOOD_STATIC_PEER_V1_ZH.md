# 新 64 点固定 Gate 的局部路由保持：独立符号核对

## 审阅范围

本记录只核对 Root 提出的短推导，不重新执行 Gate、不重新计算 768 个距离或两个最小值。输入证据为本次原始 REPLAY_REPORT_V1.json：66106 B，SHA256 b75caf682955c056f9db7673b545b76dd1f1dcf96da11f396f224b771a6cdf18，Git blob f92de8156780739c65aa0e5ea6af7a9b2341bd93。该执行的 64 个有效 query 均为 outside_all_fixed_balls。

Root 从上述已存整数距离及固定半径给出的元数据值为：
- min(d_ij - R_j) = 1307181211270；
- k_min = min(floor(sqrt(d_ij)) - ceil(sqrt(R_j))) = 252382。
本独立审阅接受这两个值作为待绑定的已算元数据，并证明下述蕴含；不冒称另做了数值复核。第一个最小值说明已存点与球的严格分离，半径结论实际使用第二个值。

## 完整推导

固定维数 n = 128、S = 65536，Q 是逐坐标对 S h 做 nearest-ties-even 整数量化。h 和 h' 是量化器所接受的有限 F32 向量，其范数按这些存储值所代表的精确实数定义。在合法域内，每个量化误差坐标绝对值至多 1/2。因此

||Q(h') - Q(h)||_2 <= S ||h' - h||_2 + sqrt(128)。

固定 center c_j，d_ij = ||Q(h_i) - c_j||_2^2，闭球半径平方 R_j。令
k_ij = floor(sqrt(d_ij)) - ceil(sqrt(R_j))。
有 k_ij <= sqrt(d_ij) - sqrt(R_j)。若量化位移小于 k_min，则对每个 j，

||Q(h') - c_j||_2
>= sqrt(d_ij) - ||Q(h') - Q(h_i)||_2
> sqrt(d_ij) - k_min
>= sqrt(R_j)。

所以 h' 仍在全部闭球外，route = 0。最后一个严格号不可去掉：原 Gate 使用闭球命中，边界等号可能命中。

取闭的输入扰动球
||h' - h_i||_2 <= 252369 / 65536 = (252382 - 13) / 65536。
因为 128 < 13^2，
S ||h' - h_i||_2 + sqrt(128) <= k_min - 13 + sqrt(128) < k_min。
故这个闭输入球在所有合法 h' 上都保持 parent 路由。这里没有从距离平方直接减半径平方来误作欧氏距离。

若 h' 被原量化器判为非有限或越界，原冻结规则独立规定 fallback parent。因此这类非法输入也不会因本结论而启用 W1；对非有限向量不定义上述欧氏距离。

## 限定结论

推导成立，无需修改 Root 的半径。它只保证这些固定 hidden 附近仍选择父分支。它不保证不同 hidden 的父 logits 相同，不保证 tokenizer/body 的扰动受该半径约束，不给 prompt 语义邻域、分布质量、iid 或总体保持结论，也不证明任何未执行的 native gated 模块。每个变化后的输入若选择父分支，应与该变化后输入自身的父模型输出比较，不能与原 h_i 的 logits 混用。

固定 body/rules/candidate 不变；本审阅新增模型、数组解码、Gate query、距离/isqrt 运算和科学执行均为 0。
