# 参数列分块：保护版候选的两阶段物理互操作预注册

## 目的与范围

已有物理v7按CE数据行分配owner，不能代替参数列分块验证。本候选固定使用已成功保护版的H/P/C与父head两行，ROG和原cloud-v3 Colab CPU各持有64个参数列，重新计算局部Gram、全局dual和局部更新。验收目标是逐位复现原来实际验证过的256个安装词值；不执行新模型，不新增质量集，也不宣称训练加速或独立数据所有权。

当前交付是方案、纯NumPy参考函数和仅合成矩阵的检查，没有provider launcher、资源管理入口、真实数组读取或远端执行。最终集成必须沿用原合格CommandRunner/CLI，并在实际读取前另行完成全源冻结。参考函数不等同于已完成物理生命周期。

## 列分块的数学等价性

令A=[H;P]∈R^{18×128}，B=[C;0]∈R^{18×2}，U∈R^{128×2}，Q=I。问题是最小化½‖U‖F²，约束AU=B。固定A=[A₀ A₁]、U=[U₀;U₁]，每个Uⱼ∈R^{64×2}对应原head两行的64个特征列。

阶段1各owner独立计算Kⱼ=AⱼAⱼᵀ，合并K=K₀+K₁=AAᵀ。若A满行秩，K正定；协调者仅求解一次KΛ=B，两个右端共享这一求解。阶段2各owner计算Uⱼ=AⱼᵀΛ。因此AU=ΣⱼAⱼUⱼ=KΛ=B。

对任意另一个可行V，N=V−U满足AN=0，而〈U,N〉=〈AᵀΛ,N〉=〈Λ,AN〉=0，故‖V‖F²=‖U‖F²+‖N‖F²。这证明所选等式问题的唯一最小能量解。局部Kⱼ可以各自缺秩，不允许各自求逆再相加；合成检查含局部均秩9、全局秩18的例子。

一般缺秩情形的可行性是B各列属于Range(A)，但本方案不会转入伪逆分支：按固定正定/条件数门拒绝，不删约束、不选列、不修正候选。

若按观察行切分，AAᵀ包含跨行块交叉项，不能简单相加两个本地行Gram。本次两个owner都持有18个条件的部分特征，只分参数列。它验证的是256个head参数的特定分块，不是14m全部参数的物理分块训练。

## 实数等价不保证逐位等价

单次128列归约与两个64列归约再相加可能得到不同F64末位；NumPy/BLAS、线程或硬件差异也可能影响Λ/U。微小差异可跨越F32舍入中点。因此256词值完全相同是本次实测目标，不是事先保证的定理。

合并顺序固定owner0、owner1，K=RN64(K₀+K₁)，不重新对称化或重排归约。记录skew，沿用eigvalsh(K)的有限正特征值及max/min≤1e8数值门，再作一次np.linalg.solve。数值谱门不冒称严格正定或舍入证明。

保存完整18×2提案残差AU−B，要求范数≤1e−8 max(1,‖B‖F)。安装是父F32提升F64后作RN64加法，再存RN32。有效增量的18×2残差AUeff−B也保存，但仅作诊断，不将提案残差阈值偷换成新安装验收门。

最终逐个比较2×128个uint32词值，连+0/−0差异也判失败。若不一致，保留完整不等索引、两组词值、残差、响应与成本；不放宽阈值、不换求和方式后重跑、不再挑候选。

## 固定来源与迟读参考答案

固定主结果SHA `19982508a8154f933959bd72b3d0849d33525ac17ca0479586c6ebfe7a5ab212`，核心结果SHA `c393b7cf34ac43dbc66239dfd9dc6e982d47e5ff68ab95f8a7c71a83ade20f63`。设计阶段只读上述JSON数组元信息，没有打开真实NPZ。

首次执行准入CONSTRUCTION.npz（860,422B，SHA `eca854628e418e105e72cddbb235546172aed9e4fbc4dcc50d39b7df6c2a9524`）及HEAD_INSTALLATION.npz（10,370B，SHA `ad42394bffb81b3ca9a000068efce584e2c285e3e26fe1400ceb34556980163d`）。初始只物化H、P、C、parent_two_rows；shape/dtype/C-order原始SHA固定在PROTOCOL.json。A/B必须新拼接，不读旧Gram、dual、proposal、effective_delta或安装候选。

整份归档字节可用于SHA准入，但这不授权解压使用禁止数组。np.load须allow_pickle=False并按允许字段惰性索引，记录每次字段读取。

两阶段新响应齐全后，先形成新U、全部新安装词值和残差，写出文件及CANDIDATE_SEALED回执并fsync。此后才读取installed_two_rows，核验固定SHA `32eee9635cb670b859c92ad39cbd617ef20ee6fe882061aabf2b4fcbaed2be2e`，只作一次互操作对照。参考函数没有持久化系统，实际集成必须实现这个屏障，不能仅凭函数名字声称已经封存。

## 精确两阶段与原资源门

1. 准入v7封存终态、完整账本及原PID已停止证据，确认原Colab job无active/unknown。原finalized registration的profile_hash/endpoint/kernel_id/session_id四字段是唯一绑定来源。
2. 固定owner0=ROG列[0,64)，owner1=Colab列[64,128)，使用新包和新目录；每条记录绑定run id、owner id、列范围、源码及输入SHA。
3. 两节点各新计算一次Kⱼ，响应绑定自身实际执行回执。两份均通过才合并并一次求解；远端失败不由本机代算。
4. 相同dual字节与相同owner输入包发给两节点，各自新计算Uⱼ和本地RN32词值。响应同时绑定原包SHA与新dual SHA。
5. 固定顺序组装、完整残差、持久化封存，再迟读旧安装词值。每阶段至多一次提交/运行，无科学循环或自动重放。

资源只允许账号qiqian的原 `pft-ce-ray-53fa14228509-cloud-v3`。每个新job先fresh inspect-key absence并核原四字段，再沿用wrapper→read-only make_plan→原隔离argv、payload重算、run成功/停止/manifest及fetch字节准入。固定两个新job key写在协议中，无manage/create/bind/replace/reconcile/release/authorize或资源回退分支。

运行来源锚是v7 TRANSPORT_STATIC_FREEZE SHA `b274f34f223f8629f0e569b286ec055e823abd6646f6323e696a8832cde9726e`，supervise.py SHA `1e9052d9824727fd308b2675984ff78e1795ebafbd8ca7ddf8c21dbe823880ba`。只复用CommandRunner、校验及有界CLI机制，不调用旧v7科学main或会创建资源的continuous_chain。root已报告v7完成43轮；完整归档原件和当前绑定仍必须在实际执行前分别准入，不用该消息代替source/receipt身份验证。

unknown、超时、非零退出、身份漂移或部分响应写STOPPED并保留原key/job id；不得无声重提。拟定整次900秒、cleanup reserve6秒；每owner120秒/120CPU秒/1GiB/1 BLAS线程；CLI沿用2GiB、metadata60秒/run180秒。仅清理自己创建且leader reservation仍保留的本机组，不承诺硬实时或硬聚合内存。

## 字节、隐私和全部成本

两个阶段用无状态作业，不假设跨作业持久缓存。阶段2重传相同Aⱼ与父行包，不能把未实现的数据驻留记成通信节省。

| 每owner消息 | 数值字节 |
|---|---:|
| 阶段1 Aⱼ，18×64 F64 | 9,216 |
| 阶段1父行，2×64 F32 | 512 |
| 阶段1返回Kⱼ，18×18 F64 | 2,592 |
| 阶段2重复同一Aⱼ/父行包 | 9,728 |
| 阶段2 dual，18×2 F64 | 288 |
| 阶段2返回Uⱼ，64×2 F64 | 1,024 |
| 阶段2返回安装行，2×64 F32 | 512 |
| 合计 | 23,872 |

两owner边界合计47,744逻辑数值字节，仅23,872属于Colab跨主机方向。若将来真正验证驻留包，每owner理论上可降至14,144，但本方案不采用这一假设。以上不是TCP流量，源码、archive、JSON/base64、CLI、manifest、fetch和失败消息须另记实际字节。

H/P来自先前已计费的模型前向；本次提取/哈希/序列化另计，历史前向成本单列。初始特征集中生成后分发，Gram和dual暴露相应几何与目标信息；不提供隐私保护或独立数据所有权。

账本覆盖前驱/绑定准入、imports、数据提取、所有CLI/owner的wall/CPU/RSS、谱诊断和求解、RN32、组装/封存/迟读、failed/unused工作和cleanup。协调者、命令和远端时钟的嵌套区间不相加；不以小矩阵计时替代完整LLM特征、反传和训练通信成本。

## 允许得到的结论

256词值一致仅说明这次固定两owner参数列流水线新生成了原已验证候选的相同head词值，不是一次新模型forward或新的质量证据。词值不一致就是本次互操作失败，即便残差很小；资源未知则为未完成。本地合成检查不能替代实际两owner运行，两类失败都不改变既有保护版成功和旧v1保护失败。
