# R14 固定金融场普通紧凑数据：事前提取与独立核验协议

## 状态和来源

当前仅冻结源码、输入身份和预算；两份源码只做 AST 解析，未导入模块、未提取、未运行独立核验、未求解 ODE。实际包装器及唯一请求须另行固定并经审阅。此步骤只重组保存金融场，不重算金融解析式、区间 jet、首达量、ODE、目标或参数字段。

完整 FIELD.json 为 6,858,811 字节，SHA256 46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6；原科学来源 bfaa82c4aab297a397be453ef85e55054c0016ed 及完整归档继续保留。独立保存复核为 0228cd6c93ed20e04e308b8fbbef1cf8eaf877e2 下 financial_feedback_field_20261230_r4/peer_review/ROOT_SAVED_FIELD_REVIEW.json，2,097 字节，SHA256 9106aca4ab2041c538692e0e28c1a6ecdf6fc76a510825a01f3acf08dbcedbec。该原记录检查 313 尝试、2504 误差身份、157 完成叶和 156 细分尝试，并保留原 12 门；转换不改变历史结果。

## 普通数据与等价变换

原叶物理区间 [l,r]，t=(x-l)/(r-l)，

P(t)=(1-t)L+tR+t(1-t) sum_{j=0}^{18} q_j t^j.

L、R、q 全部由原 binary64 精确提升为 Fraction，同时保存原 8 字节十六进制表示，包括有符号零。21 个幂系数：

- a_0=L；
- a_1=R-L+q_0；
- a_k=q_{k-1}-q_{k-2}，2<=k<=19；
- a_20=-q_18。

提取器逐项加减散入系数；独立验证器使用上述直接公式，不导入提取器。全域仍为 [0,16]，保留全部 157 原叶次序、深度、端点、完整共享节点、原 admission、精确 BASE、最大 delta_g 和每叶全部 8 项 error_terms。原失败细分保留在完整来源。紧凑表不伪装成完整原 FIELD。

输出 ordinary JSON 是数值表示，不含压缩容器、动态代码或网络下载逻辑，不会在云中解压或重建 6.8 MB 原文件。后续消费者必须绑定独立验证通过的表 SHA，并构造独立、不可变 Fraction 运行表示；新模式不能自动沿用旧 R11 原始输入 loader 的准入。

## 独立误差路径

验证器读取原完成叶的 21 项 left_jet、21 个保存 Taylor 系数、next_derivative 和两节点包含区间，按 Fraction 重算：

coefficient_error = sum_k max(|p_k-w^k jet_k.low|, |p_k-w^k jet_k.high|)；

taylor_remainder = w^21 max(|next.low|, |next.high|)；

beta = coefficient_error+taylor_remainder；

node_error = max_{左右节点及区间两端}|保存节点-区间端点|；

q_rounding = sum_j |q_j+sum_{k=j+2}^{20} p_k|；

coefficient_norm = |L|+|R|+sum_j|q_j|；

floating_error = 64/(2^53-64)*(1+coefficient_norm)+2^-900；

total = 2 beta+node_error+q_rounding/4+floating_error。

全部 8 项须与原叶及紧凑表精确相等，最大 total 须与原 maximum_error、原复核和紧凑 delta_g 精确相等。使用原保守 total，不偷换为较小的 real_polynomial_error_upper。此步骤继承原区间包含性，不重新生成解析 jet，不声称独立重证整个金融模型。

## 事前大小门修订

原 7721ce6f8a0ddc3fc8286633bf3eadd7547b5b18 把 512 KiB 写为估计。为保留所有有理误差项和节点包含，在任何提取前根节点明确允许把普通表硬门固定为 2 MiB。保留旧估计及原因；若实际超限则失败，保存大小和 SHA，不删项、不压缩隐藏、不改门重跑。

2 MiB 单件低于正式 private CPU600 的单件 4 MiB，但不自动满足最终全部输入 8 MiB、源 256 KiB、manifest 128 KiB 等门；最终包仍须逐项计量。public profile 不支持 input-ref，不通过 URL 或压缩源码绕过。完整原件的离线提取、准备和运输成本单列。

## 唯一有界预处理

逻辑请求 hcsn-r14-compact-input-20261231-v1，两个依次进行、独立记录身份的进程：

1. extract_compact.py：固定 FIELD 和原复核，输出 COMPACT_FIELD.json、EXTRACTION_RESULT.json。
2. verify_compact.py：固定 FIELD、原复核、实际提取收据和紧凑表，输出 VERIFICATION_RESULT.json。

每进程入口前必须实际施加单 CPU、AS hard/soft<=256 MiB、25 秒外部墙钟；内部另有 20 秒完成门。包装器尚未冻结，不声称限额已执行。顺序运行，不把两个 AS 上限冒充平台 cgroup 上限。准备、核验、写盘、读取、封装、运输及所有失败独立计费。启动前检查持久路径、容量和既有身份；若路径已有结果只恢复，不覆盖/重启。

提取成功路径：2 原件读取，157 叶，5966 次系数散入加减，1 候选写入并读回，2 原件后核验，共 7 门。lift_addition 是一次有理加减，不是总指令/FLOPs。

独立正例：157 叶、3297 binary64 身份、3297 系数身份、1256 误差项身份。仅附加 8 个固定表示破坏：缺末叶、首节点位串归零、首 q 加 1/1000、首叶第 10 系数加 1/1000、delta 归零、首叶 total 归零、原 SHA 归零、degree 改 19。记录确切变更及变更对象 SHA；仅明确 ValueError 算预期拒绝，超时/内存/其它异常为实际失败。

验证共 9 尝试、1 完成正例、8 拒绝。合并上限：leaf_attempts<=161、completed=157、bound_reconstruction_attempts<=158、coefficient_identity_attempts<=3330、binary64_identity_attempts<=3343、error_term_identity_attempts<=1264。结束复核四输入和源码。当前叶、完成前缀、写入阶段、失败分别持久保存，不用 exit0 代替六门。

## 输出及后续接口

提取成功仍为 independent_verification_completed=false、qualified_for_science=false。独立验证通过才标数据 qualified_for_science=true；仅说明表示和继承前提合格，不授权新 ODE，也不是 R14 系数场/多目标编辑通过。

后续 14 状态求解器保持原 349 步、0..64 完整残差、物理 readout 交集。采用 25dd00d733b2ce10323577f73ef1b9d7defcc720 的 error_kernels.py：7 名义系数加联合 L1 读出半径，数值半径查询只计一次；逐系数场误差和有号七次余项分开。原核解析资格 de0c75122e0645019d723a03ed4d0f224ab2f08b 独立保留，本协议不重复它。

实际参数由后续包装器绑定绝对路径及源码/收据 SHA。入口：

python -I -B extract_compact.py --field FIELD.json --proof ROOT_SAVED_FIELD_REVIEW.json --output <fresh-directory> --source-sha256 <frozen-source>

python -I -B verify_compact.py --field FIELD.json --proof ROOT_SAVED_FIELD_REVIEW.json --compact <actual-candidate> --extraction-result <actual-receipt> --extraction-result-sha256 <actual-receipt-sha> --output <fresh-result-file> --source-sha256 <frozen-source>
