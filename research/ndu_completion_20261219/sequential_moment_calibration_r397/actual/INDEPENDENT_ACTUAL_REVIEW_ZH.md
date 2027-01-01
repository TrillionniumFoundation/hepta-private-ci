# R398：R397 唯一实际的独立保存数据接合

## 结论与范围

**独立保存数据审计通过：3838 / 3838 检查，状态为
`PASS_SAVED_DATA_ARITHMETIC_JOIN`。** 新审计仅运行一次，工具 chunk 为
`9b7222`，exit 0。没有导入、调用或重新执行 R397 的 candidate、qualifier、owner、
launcher；没有调用 sqrt/isqrt、H、HIA、模型、provider 或 solver。原 R397 实际保持原字。

本次独审核对的是保存原件及其中的精确算术。R397 的统计定理前件、真实物理尝试计数、
实际回执区间、部署偏差、H 的真实斜率与根存在性仍是外部义务。这次通过不等于真实
encoder 已校准，也不等于策略已激活或真实费用已经结算。原 SOURCE_ONLY 独审保持为
独立历史证据，其完整包 blob 为 `2f81ceb515744da05352e2850ef742f28cc9247a`。

## 原件身份与唯一实际

原执行根为 `/home/agent/ndu-sequential-moments-282018-r397-v1`；操作 key 为
`ndu-sequential-moments-282018-r397-local-v1`。原工具 chunk `459d1f` 的保存响应
exit 0，与原 launch 请求、stage 请求、正常 parent request 和 parent RESULT 逐字段一致。

| 原件 | bytes | SHA256 |
|---|---:|---|
| 原 RESULT.json | 354464 | `7216d6da80902f62bc10317cc3adcab78ba59495917bf556e126c8b2fbcdb696` |
| 原 RUN_FREEZE.json | 1502 | `8416bea063f7028fb342e95776c57189cacf480097499e9743a7a1f634b56efe` |
| 原 child stdout | 368 | `74f45b5d7604f946bcbcde612f00d5b25f244266ad52b8f36798ea15b21be4e6` |
| 原 child stderr | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| 原解释器 | 13363368 | `ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796` |

原 parent 保留 `launch_attempted=true`、`launch_returned=true`、`terminal_known=true`、
child exit 0、完整双流及空 first/secondary/io errors。没有 timeout 或 termination request。
原完整 stdout 将上述 RESULT pin、154 进入、142 返回、12 拒绝及未准入标志一起绑定。

七个原 source 成员在 freeze、START、RESULT 的 before/use/after 与本次实际读取中全部一致。
解释器完整字节也与原 before/after 一致。新审计自身另外保留 22 个输入 before/after 和
4 个审计 source/spec before/after，均无身份变化。

范围限定：原工具 envelope 的 `output` 与 parent RESULT 相同，但 envelope 没有单独保存
外层 stderr 文件。因此这里只认完整可见工具响应，不补造“独立外层 stderr 为零”的原件。
已核验的完整双流是 parent 实际保留的 child stdout/stderr。

三个时钟分别原样保留：原 owner `229269266 ns`、原 parent `619395716 ns`、原工具
`0.834667194 s`。没有把它们相减解释为计费、overhead 或可加成本。新审计自己的 elapsed
为 `508311044 ns`，其工具 wall 为 `0.98036905 s`；也不作跨时钟可加性声明。

## 独立检查方法与实际计数

| 核查对象 | 数量 | 独立方法 |
|---|---:|---|
| 固定公开调用 | 154 | 完整输入菜单、名称、返回标志、精确错误与每条 journal 对应 |
| 正常返回 / 预期拒绝 | 142 / 12 | 逐条返回数据与 ValueError 精确消息，拒绝没有伪造返回 |
| 公开半径见证 | 134 | 重建联合预算，整数移位核最小 q，平方核保存 ceil root |
| 校准内部半径见证 | 4 | 同一平方检查；零支持项明确未用于统计坐标 |
| Bernoulli 前缀 | 128 | 用稠密数组递推重算全部尚未越界路径、首越界及累计越界 |
| 联合矩校准 | 4 | 从原 atom 逐坐标求均值、未决宽度及两份 bias |
| 条件 NDU bound | 2 | 独立代入均值、中心二阶矩、方差、风险和逆斜率误差公式 |
| Beta 决策 | 2 | 直接按两个后验分支算观察价值与 STOP |
| 直接风险比较 | 6 | 原事件均值与 `E[Y²]−E[Y]²`；核全部 12 个保存风险根区间 |

公开调用数不包括内部 helper 的额外工作；138 个半径见证也不被写成 138 次新求根。
审计只验证保存的整数。那条故意超过输入位宽的拒绝实际保存 `maximum_fraction_bits=257`，
被按拒绝前缀保留；没有将它错误地断言成成功输入的 256-bit 界。

### 半径外包围

对每个保存输入，审计用独立整数乘积计算

\[
\delta=\frac{\alpha}{e(e+1)Kpn(n+1)},\qquad
N=q2^{2t},\quad D=2n.
\]

同时验证 `δ.num·2^(q−1) ≥ δ.den` 与前一 q 失败，并验证保存整数 k 满足
`(k−1)²D < N ≤ k²D`。归一半径必须等于 `min(1,k/2^t)`。没有调用整数平方根或
重新生成半径求解结果。

六条边界项的实际 q 为 `13, 24, 19, 39, 67, 12`；保存 k 为
`653, 111, 25250, 572, 24858921, 1`。相应半径为
`1, 111/256, 12625/32768, 143/1024, 24858921/4294967296, 1`。
四个内部见证也全部满足平方条件；零支持的内部计算被原 journal 标为
`used_for_statistical_coordinates=false`，其公开校准半径与误差仍全为零。

### 128 步全部路径

审计从长度一的稠密数组 `[1]` 开始。第 n 步 j 次成功的流入数，是上一步 j−1 与 j
两个位置之和；仅保留 `|j/n−1/2| ≤ saved_radius[n]` 的计数。累计越界数直接计算为
`2^n−sum(survivors)`，与原 qualifier 的字典扩展及 absorbed 更新实现不同。

每一步的所有 surviving_counts、first_crossing_paths、ever_crossed_paths 和半径全部与
原记录相等。第 33 步第一次有越界路径。最终精确概率为

\[
\frac{987883231985355358030897587465}
{170141183460469231731687303715884105728}>0,
\]

且不超过有限已分配预算 `32/645`。这个有限 iid Bernoulli 面板的精确核验不替代
任意异步潜在结果、所有 epoch/key 或无限时刻的定理前件。

### 未决回执、联合 atom 与两个 bias

固定 8192 个声明的提交中，4096 项处于未决状态。审计保留其合法联合 anchor，而不是
删除样本或当作真实成本已经归零。未决版本的八个坐标宽度全部是 `1/2`；同一提交前缀
全部结算后宽度变为零。anchor 的费用矩 c0 为 0，完成目标矩 c0 为 `1/2`，这正说明
数值 anchor 不等于真实费用账本。

partial case 的两个偏差分别是 `b_sample=1/64` 和 `b_deploy=1/32`，审计验证二者都进入
误差，合计 `3/64`，不能只计一次。其未决宽度为
`(0,0,0,0,1/2,0,1/2,3/4)`；归一统计半径为 `1/8`，最终八维误差为
`(11,11,11,11,43,11,43,59)/64`。零支持 case 所有坐标确实为零。

### NDU 单步误差与保存的风险区间

两条 bound 使用已声明 `B_V=2, beta=1/4, m_H=2`，共同 payoff 盒为 `[-3,0]`。
审计独立求得均值误差、中心二阶矩误差、方差误差及风险误差，最后除以声明的 m_H。
两个精确 backup-error 分别为

\[
\eta_{pending}=3125475/1048576,\qquad
\eta_{resolved}=274659/1048576.
\]

这里并没有执行 H。原报告中的 actual_h_slope_verified、root_existence_verified、
statistical_coverage_verified、policy_bound_admitted 等标志都仍为 false，不能因上述算术
通过而升级为真实 H/部署保证。

六个 continuation 向量逐一重建原事件 payoff，均值用 `Σpy`，方差用
`Σpy²−(Σpy)²`。对每个原风险带 `[L,U]`，由其端点反解保存的 root 带：
`root_lo=1+(mean−U)/(beta delta)`、`root_hi=1+(mean−L)/(beta delta)`。
审计核 `2^24` 缩放后的整数、严格 floor-square 条件、相邻 ceil 条件以及完整外包围，
然后检查六条最大带间差均被原 pending risk-error 上界支配。12 个根带均通过，没有新
风险求值或平方根调用。

### 相同一阶预测不等于学习状态充分

Beta(1,1) 和 Beta(100,100) 的一步预测概率同为 `1/2`。安全臂固定为 `1/2`，一次
观察后再选臂，gross VOI 分别为 `1/12` 与 `1/804`。观察费 `1/24` 后，两个净信息价值
分别为 `1/24` 与 `−65/1608`，决策确实相反。完整观察价值分别为 `−11/24` 与
`−869/1608`，STOP 值同为 `−1/2`。这条保存数据核验保留有限时域和 identity H 的范围，
不改写成无限时域收缩或真实学习系统的充分性结果。

## 新审计的完整保全

新审计身份 `ndu-r398-calibration-saved-join-v1-once`，执行前源码 checkpoint 已保存为
不可变 Git blob `7d723da652857ed5fe9740a1aa012a9983df0ec1`，完整读回相等：
57086 bytes / `3ecad54daba40bd5bb31e49bf5c267eb7ed65434a8c2fa3e6afbb2ffb7e364fb`。
审计 freeze 为 5845 bytes /
`2272397f7de0a0f4f0d766c9e35a2330280d25b596d19ec21c7c59a501ede75c`。

新 AUDIT_RESULT 为 **431436 bytes** /
`c0f189c647315bfcce8174404cc703d762da5c9d1a27f7effe34c83b4bce4401`。
完整 3838 条检查、128 条独立路径记录、所有平方见证和独立矩/界结果均在该文件；
first_error=null、secondary_errors=[]。新审计单 CPU、nice 15，CPU 10/15 秒、AS 256 MiB、
FSIZE 8 MiB、FD 64、CORE 0；这些是执行限制，不是统计/费用前件。

最终 archive 包含原实际的全部 14 件执行目录原文件、7 件根端 launch/stage 原件、
原 SOURCE_ONLY peer 全包、此次审计源/冻结/实际工具响应和完整 AUDIT_RESULT。
解释器本体没有在 ZIP 重复储存，完整 pin 及审计前后读核都已保存。原 source 和实际
没有被修改；普通 Git refs 没有由本 peer 更新。最终完整包的 pin 以独立
`PACKAGE_SEAL.json` 与持久化 receipt 为准。
