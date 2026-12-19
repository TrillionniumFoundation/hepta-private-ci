# Affine y,z 条件步独立数值与 Rust 类型审阅
## 结论与固定身份
本声明范围内未见剩余静态阻断。该结论是源码、类型、数学和纯数据核对，不是编译、测试或生产准入结果。
审阅包为 ef65fbecb216ec74448bb178b728c6022ebd2917；基线固定 6a6e9c0d5569af86f5b7842150af0e639d0d0be0，tree e2cf765eabc74b729d04d6237c49f58df36fb4f4。
core 50f1b908055209ad623d9c8eaef60e2391af949e（359 行 / 14,148 B）；tests 39c6ac9d77fc065cfefb39e274e54cf051b5d6f7（294 / 14,631）；lib 64574bd53bf6c5f181200bdbf692be917de95a98（219 / 9,630）。
合同 4427eee78c2c15c9693dd26eb06869bdb44dde4f 全 44 行，精确 delta d8c6caaae9599f98668681e8174b557af03562c9、完整 patch f4070fc0056510f8f0060e89a28040ec648e1b11 均独立读取。
## 实际审阅范围
上述三 Rust 全文、合同及六件配套原文已读；九 payload 的 UTF-8 长度、SHA256、Git blob 及声明行数全部独算吻合。
正常固定 ref 重取原 lib a09e111514a3b89ebaba020ae746512853215b7a，完整两替换正反恢复；统一 patch 的三路径、四 hunk、旧新上下文均逐字正反恢复。
源码最小增量为 +661/−0，原 lib 每一行仍按原序保留；附合同为 705 行。给定 patch 原文重发两个未变锚行，原始 +/- 计数实际为 +663/−2，含合同的原始编辑计数为 709，均未超过 800。
初版独立文本 reader 漏识普通 diff 元数据头，随后误将原始 +/- 数直接当最小源码增量；两项 reader 负结果及修正保留在 checks。没有修改候选、运行候选或把 reader 错误归给 Rust。
正常 404 独核 codex-rs/AGENTS.md、hepta-ndu/AGENTS.md、src/AGENTS.md 及两个新路径；根 AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已读，ROOT 的禁止执行范围优先。
实际 Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4 全读，pretty_assertions 确已声明；workspace 7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8 的 package/edition 段确认 edition 2024。
FixedQ32 3c2674dce405fd20f254f5f1816654aae99d7c13、Digest32 c85e530f710878c4e0bcaaf58b3e0908a19e5b06 与 types lib c0e76d806aa32d554bf288b7feb1528b47c77f0f 的相关全文已读。
InformationContext/cost 源 a2fff133e3a1ef65b6a353a8700a6e0f3a90c553 的 1–205、311–333，以及 identity 5dd1c69efc956909c17662932ce08daf973c178c 的 authority 310–397 已核；未冒称本次全文语义审查这些较大源。
旧 conditional aeb063abbdab7e4bfeb51215eed30a59a0cf9ccd 正常身份重核；本次不重写旧三 profile、recursive、owner、WAL、科学源码或权限。
## 条件步、量纲与费用
以 s=2^16、Q=s²、M=10^6，输入精确表示 p=P/s、W=E/s、κ=K/s、β=B/s、Δ=n/M。输出保持已声明创新坐标，没有自动白化。
完整质量为 ΣP=s，零均值 ΣPE=0，协方差 MΣPE_jE_k=n s³ δ_jk；检查发生在输出前，不归一化、不替换随机时长。
n 被声明左可知且在 1..M；RandomMacro 拒绝。精确 dyadic 矩条件还要求 n 为 15625 微秒的倍数；不满足时由 covariance 门拒绝，而非偷偷近似。
右端净值 ξ=v−right_fee 的实际界为 [−128,64]，不是 [−64,64]；Pending/Unknown 在零物理概率或零倾斜权的行也拒绝。
非负 ℓ=1+κ·W 满足 Eℓ=1。解析有限步为 Z=E[ξW]/Δ、U=(E[ℓξ]+Δr)/(1+βΔ)，报告值为 U−new_left_fee。
因此该 driver 的 y 是 U；新增左费是该步外的 utility jump，右费被同一个隐式折现因子作用。既付费用不会再次扣减，其真实财富/预算作用仍应由外部状态表达。
固定同一 law、坐标、driver、费用、时长，continuation 比较与 1/(1+βΔ) 的 supnorm 界成立；它不等于旧连续 exp(−βΔ) profile，也不等于一般 BSDE 求解器。
有限原子无默认 PRP。原精确 R=ξ−Eξ−Z·W 满足 ER=0、E[RW]=0，但 R 可非零；源码返回区间，不能说各独立区间端点本身具有零矩。
## 整数与向外区间核对
独立从原单位通分并约掉一个 s：A=ΣPLX、T=ΣPX、B_j=ΣPE_jX。
N=M A+n r_raw s³−left_raw s²(Ms+β_raw n)，D=s⁴(Ms+β_raw n)>0；这与实际 source 一致。
|N|≤1280 M s⁵<2^111，D≤17 M s⁵<2^105；R 分子界为 768 M s⁵<2^110。128 行在 mass 门前的粗 moment 界仍小于 2^75。
Z=M B/(n s⁴)，R_i=(n s³X_i−n s²T−MΣE_ijB_j)/(n s⁵) 的比例及区间符号选择已逐项核对。
32 轮 Euclidean 商/余数递推避免构造 2^32N；负数也得到 floor，非零余数才把上端加一。余数倍增界小于 2^106，最终转换显式检查 i64。
保守 |Y|≤256、|Z|≤128M、|R|≤768M，Q32 原整数均可容；未 clamp。最多 134 个包络、8,576 次固定商位迭代，shape 门在摘要和逐行算术前。
子输出只有仍落在下一步 continuation 的 [−64,64] 域时才可递归输入；没有把宽区间裁成可接纳值。
## Rust 与真实 fixture
Copy/Eq/Clone 关系由实际类型闭合；InformationCostError/Observation 的 Copy 允许借用 request 时按值读取。Digest32 的 Ord/Copy 满足 BTreeSet，固定维度数组/Vec 的访问受已核长度控制。
receipt 的 PartialEq 足以支撑现有断言，不要求新 Eq/serde。Display 保 Debug，Error 默认 source=None；无 owner/action/恢复副作用。
#[cfg(test)] 的独立测试路径及全部 11 个真实叶逐字对应 manifest；pretty_assertions 由既有 dev-dependency 提供，没有再引入未声明依赖。
手推配对反转 ±1/10、Z=±2；右费 −7/10 与左费 −9/10；二维同步旋转 5/36、Z=(4,2)→(−2,4)，非同步 κ 不能维持该值。
三原子例 R=(1/2,1/2,−1/2) 非零；二层原子递归包住 1/100，子舍入给 Q32 [42949672,42949674]；极值 −1280/17 与无折现 −256 的期望值成立。
未知费用、RandomMacro、精确 moments、零 tilt、128/129 行、4096/4097 history、身份与 DENY_ALL 边界均按真实 fixture 阅读；以上是手推和静态语义核，11 叶尚未运行。
## 范围与后续准入
profile/input/evidence 绑定完整原参数、history、行与输出；digest、KnownAtLeft、Measured 标签都不认证真实 law、时钟、费用或生产 owner。
四项 continuous/model/critic/owner error_upper 始终 None，权限为 DENY_ALL；无 policy 优化、随机策略拼接、部署或科学质量结论。
独立 checks 共 112 项通过，包含全部身份、双向文本、固定依赖与整数上界；不包含 AST、编译、测试、模型/H 或 ref 操作。
本 peer 绑定 6a6e 的 lib a09e；ROOT 正接收新的 CI 后处理结果。应用时必须 fresh 核当时 lib 前像并重放这两插入，不能以旧 lib 假定新基线或把旧 CI 算作本候选通过。
