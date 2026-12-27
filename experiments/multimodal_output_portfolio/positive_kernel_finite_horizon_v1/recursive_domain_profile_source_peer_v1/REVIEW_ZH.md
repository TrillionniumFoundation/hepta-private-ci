# 递归域 profile V1 独立源码审阅

## 结论和固定对象

在本次完整静读的范围内，未发现要求修改冻结源码的确定阻断。该结论允许根代理继续决定是否执行原定的一次有限资格；不表示资格已经通过，也不授权 native、模型或生产接入。

唯一审阅对象为 `runtime_hia_recursive_domain_profile_v1` 的十成员 manifest：

`825b00a3990931b584ef70508d2078e07924230d9d844c525263db37385627af`。

完整包为 76,930 B，SHA256 `6bd68217972179478ffa995a4d45bc4ba068316200f005e64455c16cdd6bbec3`。六份 Python、协议、固定矩阵、输入绑定与待执行请求均已全文读取。另全文核对原 B2 的 `modal_finite_objective.py`、`modal_native_adapter.py`、`mm4_fees.py`，以及根的递归域 V2 推导和保存的成本结果。B2 1,311,551 B 原公开 RESULT 本次核完整字节身份，桥的实际字段/顺序按已读原生产源码核对；本审没有重新验收 B2 的完整科学归档。

独立 `inspect_static.py` 仅做字节、JSON 元数据、AST 与不执行的 compile 检查：45 项通过；十源与包内原文逐字一致，六个 Python AST 通过，七个列出的既存公开输入 pin 均匹配，两份继承 IO/runner 原字一致。该 45 项不是数学案例、不是新的资格执行。候选导入、候选函数、C0/CE/exp/log/tanh、native、模型、目标、H、Git、Rust 调用均为零。

## 1. 单节点数学条件确实足够，但有明确的条件范围

这里比较的是同一固定节点、固定正 raw masses、固定 increment 两点和固定系数下的孩子值。令

\[
q=\frac{w_-}{w_-+w_+},\quad p=\frac{w_+}{w_-+w_+},\quad d=x_+-x_->0,
\]
\[
F(u)=(1+\rho)u+\kappa u^3,
\quad F(u)=qv_-+pv_+-A\tanh^2((v_+-v_-)/d).
\]

源码没有强设真实 covariance 为 1。两点回归的 `Z=(v_+-v_-)/d` 对任意正两点质量成立，不要求 increment 的精确均值为零。

`domain_profile.py:220–235` 的符号/质量/尺度门给出

\[
|x_-|\ge\frac78\sqrt{p/q},\quad
x_+\ge\frac78\sqrt{q/p},\quad
K=\min(p,q)d^2\ge\frac{49}{64\max(p,q)}\ge\frac{49}{60}.
\]

在 \(I_b=[-b,1]\) 上，\(|Z|\le(1+b)/d\)。写 \(\tau(z)=2\tanh z\operatorname{sech}^2z\)，则 \(|\tau(z)|\le2|z|\)。两个孩子偏导的分子分别为 \(q+A\tau(Z)/d\)、\(p-A\tau(Z)/d\)。源码逐 action 实算 `K−2A(1+b)>0`，故整个共同盒内两个偏导严格为正；这比仅检查保存点的导数更强。

系数门 \(\rho\ge1/20,\kappa\ge1/50,A\ge1/10\) 包含证明所需的 \(\rho\ge1/20,\kappa\ge0,A\ge0\)，上界仍取原盒。导数之和为 \(1/(1+\rho+3\kappa u^2)\le20/21\)。因此源码的 \(\lambda=20/21\) 是固定系数单节点对孩子 sup 范数的上界，不是对变化的 owner、参数、law 或完整训练图的无条件收缩结论。

对角点的风险为零。由单调性和奇三次函数可得

\[
-\lambda b\le F^{-1}(-b)\le u(v_-,v_+)\le F^{-1}(1)\le\lambda.
\]

扣除完整后置费 \(c_m\ge0\) 后，\(c_m\le b/21=(1-\lambda)b\) 恰好使下界不低于 \(-b\)；上界不超过 1。`domain_profile.py:239–244` 对每个模态同时核费上限和两个端点，没有遗漏第四个 current，也没有只凭 visible_count 放行。

名义盒统一余量为 \(49/60-(1+2/5)/2=7/60\)。word-real 盒的半径比 \(2/5\) 大 \(1/45035996273704960\)，源码分别计算，不以名义盒代替保存词。本 peer 没有重新执行这些谓词或保存成本检查器。

## 2. 四模态费用与完整 Stop/terminal 边界

与原 `mm4_fees.py`、`modal_finite_objective.py` 比较后，费用位置正确：

| 项目 | 本 profile 使用位置 | 与原 B2 的关系 |
|---|---|---|
| terminal[m] | 从该模态两叶 gross 中扣除，形成 C0 孩子值 | 原 `float(gross−terminal)` 的精确实数参考 |
| current[m] | C0 逆函数之后扣除 | 四项分别核验，不能移到逆函数内 |
| dynamic_root | C0 之后、动作比较之前 | 包含四个 residual 的既定共同成本 |
| critic | 动作 CE 后仅扣一次 | 为范围证明可等价平移到每个 action 端点；没有穿过非线性 C0 |
| Stop | gross−static_total[15]−critic | 是原付费 routed Stop；不是免 critic 的 free static 基线 |
| context | 固定规范化 CE，零额外 context 费 | sup 范数系数为 1，不另乘一次 C0 的 \(\lambda\) |

`original_fees` 使用原 emit/refine/extra 的 F64 词对应精确分数，新增规范单价仍为 \(P=1/2000\)。static 的 16 项、terminal/current 各四项、dynamic_root、critic、原 policy/source SHA 以及 `hardware_time_calibrated=False` 全部通过 dataclass 精确相等门，不能用总费用相等替代位置相同。R04 特意保留一次跨 C0 搬费但路径总费不变的拒绝。

Stop 和八个 terminal 均要求完整 gross 区间在 `[0,1]`，并检查完整净区间属于所选盒。即使一个区间越界只发生在远端，也不会仅检查其中一个保存点。实际 child 两词还单独按精确实数核盒。

应保留源码已经明示的差别：canonical `gross−terminal` 是精确实数差；原 native 的 child 是该差经 F64 转换后的保存词。两者在本 profile 中**没有被声明逐字或实数相等**，也没有借此完成 IEEE 误差外包。

## 3. B2 公开保存字的桥接范围

`b2_bridge.py:91–159` 先核完整 B2 RESULT 的固定长度/SHA，再读 baseline/shared 各两行。四份合同对应两份物理 context 的两个 arm，不是四份新数据，也不是四次新模型运行。

原 `ModalNativeAdapter.forward` 的 `client.linearize(conditioning_digest,q,p,xm,xp,ym,yp)` 顺序与桥从六个 `input_words` 切成质量、increment、child 的顺序相符。系数来自公开 JSON float 回编码；桥明确标为 `public-json-f64-projection`，未冒充原 typed capture 的重新恢复。路由五词从完整 `<f8` descriptor 的原 hex 取出，长度、shape、dtype 和 SHA 均有门。

原 `actual_external_net_fractions` 的顺序是 Stop 后接四模态各 minus/plus。桥给 Stop 加回 `static15+critic`，给其他八叶加回 `terminal+current+dynamic_root+critic`，正好恢复原 exact gross；没有再运行 codec、打分或目标读取。

原 B2 `whole_box` 异常只是记录为诊断，原 objective 仍可继续。**原 normal 成功不是共同域通过。** 新 profile 重新核自己声明的盒和门，并继续输出 `actual_native_or_production_admitted=False`，因此没有继承这一错误推论。

## 4. Raw、IEEE、来源及整图界限

以下范围必须随未来结果保留：

1. 五个 finite log words 在本模型中先定义精确指数再规范化。原 raw log mass 偏移没有被置零；raw/IEEE 两种 `admitted` 均为 false，上下误差 allowance 均为 `None`。
2. 本接口要求五个 finite log words，因此覆盖当前完整五动作支持的参考模型。它不是接受 `-inf` 的通用 forced-Stop 策略接口；terminal/Stop 的净值域检查不应被解释成已实现任意稀疏策略编码。
3. `node_identity/source_sha256` 是声明身份，完整 `contract_sha256` 绑定输入，却不自行证明物理 owner/request 来源。协议对此已有明确说明。
4. `declared-mathematical-intervals` 是调用方提供的前提；B2 桥的 `saved-hard-exact-points` 只涉及固定保存行。未来节点的 gross、law、费用、参数仍需完整合同。不能从当前四合同推出完整可达域或共享 NN 全局性质。
5. 原 context 的机器 log word 没有重构，桥明确采用新的规范化 equal-two-context 参考。因此当前输出不能直接作为原 B2 机器总 NDU 的已验证改写。

这些是已在源码/协议内声明的适用边界，不是需要通过扩大本次资格矩阵解决的新增阻断。

## 5. 固定 39 请求矩阵与保全顺序

逐段展开原 loops 后，矩阵与实现相符：

| 组 | 请求 | 正常返回 | 预期异常 | 判断 | 检查重点 |
|---|---:|---:|---:|---:|---|
| R01 | 6 | 6 | 0 | 12 | 两盒、原边界词、raw/IEEE 未知边界 |
| R02 | 6 | 6 | 0 | 10 | cap/cap+1 两盒、全部四 current、原保存成本 oracle |
| R03 | 5 | 5 | 0 | 5 | 质量、尺度及 rho/kappa/A 分别拒绝 |
| R04 | 5 | 5 | 0 | 5 | 四 current 单独加费及跨 C0 搬费拒绝 |
| R05 | 4 | 2 | 2 | 4 | Stop/terminal gross、缺模态结构 |
| R06 | 4 | 0 | 4 | 4 | 不支持域、未知 raw/IEEE、NaN 词 |
| R07 | 9 | 9 | 0 | 10 | 一次 B2 桥、四合同×两盒 |
| 合计 | 39 | 33 | 6 | 50 | 78 份 typed 请求/返回或异常 |

其中 `admit_node` 34 次，计划为 13 admitted、15 完整数学门失败、6 结构/模式拒绝；其余是三次 fees、一次 word decoder、一次 B2 桥。它们是一次七组资格的内部边界请求，不是 39 项独立实验。

`Suite.call` 在候选调用前保存完整请求；返回或异常保存完才做拒绝类型、语义判断。`Suite.group` 先保存判断集合再 assert。首错保留已完成 group、请求/返回计数和 traceback；不补造未返回结果。完成时先保存完整 RETURN，再核固定计数、进行一次独立 typed 读回，最后核实际使用的 B2/cost-result 原件前后身份，才写 passed RESULT。

独立 reader 不导入候选类型；逐字核 78 份原件，并核三个 dataclass 字段集、Fraction/tuple/bytes 标签和完整图遍历边界。它不是第二次数学判定器，也不单独重建 API 调用的所有语义配对；后者来自固定 runner 的序号/index、原请求和组判断。未来实际独立验收仍应一起读这些原件，不能仅看 reader 的 passed 标签。

输入绑定中列出的七个旧来源 pin 本次都已静态核对。资格实际消费并前后核验的是 B2 RESULT 与 cost V2 RESULT 两件；另五件是保存的来源引用，不是本 runner 执行的完整旧资格 normal/归档准入。这与协议的“已保存成本 oracle”范围一致，本 peer 不把它扩称旧资格全链运行验证。

## 6. 资源与失败范围

继承 runner 的 child wall 为 55 秒，CPU soft/hard 为 40/45 秒，地址空间 512 MiB；单原件 8 MiB、child 总原件 32 MiB。outer ZIP 与全成员 CRC/SHA/原盘逐字核验在 child wall 之外，协议已经明确不声称全进程族总时限。两个旧 IO/runner 已独立确认逐字继承。

输出和 ZIP 使用 create-only，无自动重试。文件 fsync 和完整读回不等于目录级掉电 ACK；hard kill 只保证已落盘前缀，不保证 child 最终原件齐全。当前静态可审不保证实际一定在资源内完成。没有依据要求本次扩大矩阵、预算或新增科学运行。

## 后续根可使用的结论

可把本收据作为**冻结十源的条件性源码同行审阅**，继续原定单次、七组、39 请求资格。成功以后仍须据实际 REQUEST/PROCESS/两流、78 typed 原件、50 判断、SOURCE_BEFORE/AFTER、INPUT_AFTER 和完整 ZIP 给出独立实际结论。本次没有生成上述实际结果，也没有把未来结果预填为通过。
