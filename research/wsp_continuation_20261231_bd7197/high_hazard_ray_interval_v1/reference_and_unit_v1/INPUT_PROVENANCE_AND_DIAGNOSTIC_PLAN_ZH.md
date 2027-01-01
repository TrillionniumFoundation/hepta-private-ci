# 高 hazard 后验权重射线：原输入已恢复与下一阶段设计

## 当前结论

原训练输入已从 Library v8 的完整历史归档中找齐。7 个文件的原字节 SHA 与冻结 joint_positive.py 的 PINS 全部相同，已经复制到新恢复目录并逐字读回。它们不是从 qualification 摘要重建，也没有重新生成任何训练行。

本阶段尚未解码训练特征或 posterior 数值，未读 1536 行开发面板标签，未计算真实区间，未选择或物化新候选。Root 唯一执行的 34 个合成边界测试已通过；它只验证通用 Fraction/F32 helper，不代表真实高 hazard 修复。

下一阶段由 HIA 准备新的只读参数分析 runner，独审后由 Root 唯一派发。范围只包含：每个 representation 原 354 条保护半空间、原 RMS 预算、实际 F32 可行区间、原候选是否仍在其中。开发面板诊断留到这一步完成以后。

## 一、确切原字节来源

完整清单见同目录 INPUT_IDENTITY_CATALOGUE.json。原输入恢复回执是：

/workspace/scratch/bd719729a748/recovery_2243/high_hazard_ray_input_recovery_v1/RECOVERY_RECEIPT.json

3559 B，SHA 0dbb1348e384754bf6f175a6b08a6618fce7edb84d70be5972bf19e689d21f0c。7 文件在该目录 original_inputs/：

- TRAIN_EPISODES.jsonl.gz：原 384 条训练记录，183544 B，SHA 4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea。
- TRAIN_FIELDS.npz：5691 B，SHA 4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06。
- ORIGINAL_CONSTRAINTS.json：95551 B，SHA 9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4。
- ORIGINAL_FIELDS.npz：1798 B，SHA e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5。
- POSTERIOR_FIT_RESULT.json：113446 B，SHA 2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718。
- POSTERIOR_FIELDS.npz：2606 B，SHA b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade。
- POSTERIOR_JOINT.npy：73856 B，SHA d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358。

来源为 library_update_v8/WSP_Hepta_Checkpoint_Evidence_20261231.private.zip（25474060 B，SHA 4fc0a380dd5b412881a780cf57b7bf818c826a3c3cad46b4aa5e3f715c19baaa）中的 original_full_scientific_archives/JOINT_POSITIVE_FULL_SCIENTIFIC_EVIDENCE.zip（2514719 B，SHA 904d930f494f11ee570491cf90a4630dc9ee7fc85c67a90efc52fa669e5920c3），原成员前缀 joint_positive_v1/inputs/。

现有两候选/parent 的确切目录为：

/workspace/scratch/bd719729a748/recovery_2243/evidence_v2/repositories/hepta-private-ci/fresh_validation_resume_v2/unique_panel/inputs/fields/

HCSN_FIELDS.npz 为 1314 B、SHA 2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee；EWMA_FIELDS.npz 为 1314 B、SHA 22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261。它们各包含 rep_prior、rep_joint_candidate，两数组均 2×48、<f4、384 B。

原 admission 固定候选 payload SHA 分别为 HCSN 3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff、EWMA 8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e。当前阶段只重核容器及数组头；新 runner 必须核完整 payload、四个拟编辑字及其余 92 字不变条件。

## 二、源码定位和不变部分

冻结 posterior_guard.py 为 5385 B，SHA 4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f。冻结验证 contract.py 为 9909 B，SHA 351152703c89f5717cb44c02b0c3e3331918baae0fca2132a016319d9042bbe0。它们实际计算两行 F64 点积后相减；不能替换成一个差分 dot 后宣称位相同。

冻结 clock_organ_20261230/model.py 的 SHA 为 8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6。其假设按 p 外层、h 内层排列，p=(.6,.75,.9)，h=(0,.02,.1,.3)。contract.joint 按每个假设 plus/minus 展开，所以末对是 p=.9,h=.3 的 q[22],q[23]，完整特征列 46,47。这是源码布局结论，没有重新执行 Bayes。

对 HCSN 和 EWMA 分别保持当前联合候选其他字，只允许

\[
(W_{0,46},W_{0,47};W_{1,46},W_{1,47})
=(-x,x;x,-x),\quad a=2x,\quad x\ge x_0,
\]

其中 x 是有限非负 F32 的实际存储值。未压缩 C-order 字节偏移为 184、188、376、380；它们不是 NPZ 容器偏移。负零数值等价不代表字节等价，真实回滚必须保留原完整 384 B。

每侧是一维；两侧的起点与 RMS 可以不同。暂不加入共用 α 或共用最终 a 的附加约束，更不允许按场景选择参数。

## 三、必须从原输入验证的身份

新 runner 不得 import joint_positive.py：该模块顶层导入 SciPy 并设置资源，main 包含 LP。只用冻结原字节和独立标量 adapter 构造本次输入。

原 joint_positive.py 的 SHA 为 0ca073a23a949c22668949a1618a23003142a6bb714c949498d7c6182de347ad。它的原身份规则应保留：

1. 训练记录恰 384 条且 split=train。POSTERIOR_JOINT 是 (384,24)、<f8、有限且全正，payload SHA e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d。不要重算 q。
2. 每侧恰 354 个唯一原索引，index、row_id、sign、role、required_margin 与 ORIGINAL_CONSTRAINTS 和 POSTERIOR_FIT_RESULT 逐项一致；按原训练行序核 row_id。保留 wrong-parent-sign 行 24220104、24220105，保留原 selected_seeds 12010000、12010004、12010007、12010010。
3. 原 2×24 parent 在 TRAIN_FIELDS、ORIGINAL_FIELDS、POSTERIOR_FIELDS 前半逐字一致，后 24 q 列为零；现有 candidate 归档附带的 parent 再逐字一致。
4. RMS 前半取 plan.rms，后半取 fit.probes.hcsn.rms[24:]，并与 EWMA 的后半及两侧完整 saved.rms 完全一致。不要重算尺度或子集。
5. 所有浮点使用原 F64 值的精确 Fraction。使用原 required_margin μ，而非 LP 曾用的 1.1μ 缓冲；原 budget 必须恰为 4。
6. 核两行中心对称、q pair 反对称、有效 q 系数非负、特征有限且原范围不超过 1+2e-12。不能从此前 accepted 标量省略原输入。

## 四、精确区间与应报告的对象

对每行，在固定当前候选上剔除列 46、47：

\[
c_i=\sum_{j\ne46,47}h_{ij}(W_{1j}-W_{0j}),\qquad
A_i=\sum_{j\ne46,47}\sum_{k=0}^1|h_{ij}W_{kj}|.
\]
\[
d_i=q_{i,22}-q_{i,23},\quad m_i=q_{i,22}+q_{i,23},\quad
\Gamma=\frac{99}{2^{53}-99},\quad\tau=196\,2^{-1074}.
\]

原 guard 的保护条件严格化为

\[
(s_i d_i-\Gamma m_i)a
\ge\mu_i+\Gamma A_i+\tau-s_i c_i.
\]

这里的 m_i 是原浮点存储数之和，不额外强迫它成为精确概率或≤1。正斜率给下界、负斜率给上界、零斜率且正右端给冲突。

预算是原 parent-relative RMS 加权两行 L1，不是候选自身 L1：

\[
C_{\mathrm{fixed}}=\sum_{j\ne46,47}\mathrm{rms}_j
\sum_k|W_{kj}-W^{parent}_{kj}|,\qquad
C(a)=C_{\mathrm{fixed}}+(\mathrm{rms}_{46}+\mathrm{rms}_{47})a\le4.
\]

与 a≥a0 及有限 F32 half 的上界相交，再由已审 helper 向内二分首末 F32 字。输出每侧 a0、全部精确线性系数/行身份、固定成本、RMS pair sum、实数端点、F32 首末字、活跃约束、原点是否通过、是否存在严格大于 a0 的存储值。

若原候选资格有效且身份正确，a0 自身必是合法格点。EMPTY 或 original_pass=false 首先是输入/构造异常；不得宣称原射线已被证明无法修复。NONEMPTY 也可能只含 a0，必须单列是否存在非平凡空间。参数分析阶段不需要物化候选，也不调用 original_certify、C.score、LP、Core 或 native。

## 五、开发诊断后置

本次新 runner 不读 1536 行开发标签。其原 gzip 已有 SHA 0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44；只是来源目录已知，不算本次调用输入。

若训练区间有非平凡空间，另行冻结的开发诊断才可分析 S(a)=c+ad、E(a)=Γ(A+am)+τ。稳健正类条件是 S−E>0，稳健负类是 S+E≤0，其他为未知。分区必须包含两个包络零点及端点等号，而非只枚举理想 score 零点。原零分数属于负类。

原每族 256 行/128 镜像对；static_iid 和 static_long_shift 门为 repairs−regressions≥13，其他四族为≥−5。可用保证正确数下界、可能正确数上界与固定 parent 正确数判定保证通过/不可能通过/未知，最终合取两侧十二门。开发集的标签驱动搜索仍须明确计账，不能以梯度或 LP 为 0 冒称没有调参数。

若随后选出新 F32 参数，它是新的候选身份，必须重新做原 guard 的实际 F64 enclosure 与真实 C.score 核验；旧 qualification 不能转移给新数组。开发门通过之后仍需未暴露冻结样本和对应新消融。当前两个 high-hazard 失败门及历史物理失败/UNKNOWN 记录保持原样，生产采用仍为 0。
