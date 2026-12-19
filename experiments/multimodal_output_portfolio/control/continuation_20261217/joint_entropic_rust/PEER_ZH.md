# count/N 固定 η Rust backup：独立源码与数学审阅

结论：本页所列最终源码、解析目标和测试范围未见静态阻断，可交 ROOT 进入正常 crate test → fmt 门。
本审阅未编译、未运行 Rust/tests/模型/H，未改源码或 Git ref；所有测试成功数量仍是前瞻计划。

## 实际全文与身份

| 件 | 实际范围 | Git blob / SHA256 |
| --- | --- | --- |
| joint_entropic.rs | 全 263 行/10,362 B | c674248f084d67d5691dde8d0e8f4042ca377ee7 / 1d074ec665bb35f9a2310ccbb7d47ba8ed4a4e49cff2280c157a603cbd9c9d30 |
| joint_entropic_tests.rs | 全 143 行/7,277 B | cf69cfd6ae3edb13708b5fc957aaa0f0a7177ceb / a71b92d6864205c5377e43d726a5378c4a6bf0c61ce583c69d83c97acce360e3 |
| lib.rs | 全部 +6 行差分；未重复审其余 332 行 | 4a7b7ba298f01667cc3d513586511687410c0940 / 19308c807b5d06299d9022519045a8d06b97ae5771beb466f19f79d383632198 |
| CONTRACT_AND_TEST_PLAN_ZH.md | 全 100 行/8,073 B | 2c27cc30ff6018c9b6b6e0e05dbcd887a6d3d662 / 747cd0c82c80bdbc8e9897e335688d3b586e9bb02857e69e21a9956f65d859c5 |
| SOURCE_MANIFEST.json | 全 47 行/1,660 B | 32a5327debb8e052d002653590fb10cbb04e0579 / 67d66bcb4c75ed60c0778669554d2a0b1d711dd934e42892831da45e1b1469c9 |

lib 的实际本地基准字节 Git SHA 为 2113de1ac60d38b3457833028fa2052dfc31d820，属于已发布 14ef7d2 阶段。
新增一条 private mod 和五条显式 pub use；对这六条的逆替换逐字恢复该基准，不覆盖上一阶段 joint 接口。
接口另依据已全文审过的 joint_world_model、原 work_control、FixedQ32/StableId 类型；没有把静态兼容判断冒充 Rust 编译。

## 联合 law 与输入身份

入口只收不可变 fitted model/state/action/private target，并在内部真正调用 predict_joint_transition，不收可伪造的公开 prediction。
返回 source 是模型查询得到的 detached clone；改变已返回 inspection 不回写原模型。计数再次核 c_i>0、Σc_i=N、K≤1024、N≤16384。
target 构造冻结有限 η>0、非零合同、有限 continuation 的唯一有界 state 表；缺 next-state continuation 明确拒绝，不默认终端值零。
target 摘要按稳定 state 排序绑定 η/C 的 F64 bit words、ID 和合同。正负零表示身份保留，排列顺序不改变对象。
原 reward raw 在 ±2^32 内且除数为 2^32，转 F64 精确；reward+C 之后是近似运算，不据此声称总体误差为零。

## 算术与敏感度独核

实数目标 V=−log(Σc_i exp(−ηX_i)/N)/η，X_i=r_i+C(s_i)。源码确实使用整数 count，不读取 atom.probability 来替换经验 law。
令 m=min X、e_i=−η(X_i−m)，则 D=Σc_i exp(e_i) 在实数下位于 [1,N]，V=m−log(D/N)/η。
d=Σc_i expm1(e_i)/N 与 D/N−1 在实数下相等；d>−1/2 时 log1p，其余 log(D/N)，是同一目标的两种数值表达。
两个求和均为 Neumaier 补偿。因 count/N 上界与 e_i≤0，分母正且和项有界；源码仍保留非有限及正质量/非零扰动下溢拒绝。
返回 w_i=c_i exp(e_i)/D 是固定经验 law、固定 η 下 ∂V/∂X_i 的近似；不是 law/generator 改变的全梯度，也不是 libm 实现导数。
没有强行使浮点权重最后一项吸收误差。weight_sum 记录实际补偿和；两个 error_bound 均 None，未证明 F64 单调性或统一误差界。

N=3 反例独核：count=(1,2)、X=(0,1/2)、数学 η=2log2 时 Z=2/3、w=(1/2,1/2)。
最大余数 Q32 的两个 raw 为 1431655765、2863311531，投影 Z 比 2/3 小 1/(6·2^32)，因此投影 CE 更高；测试的 >1e−11 符号和量级正确。
实际 Rust η 是 2*LN_2 的机器 word；协议已说明解析参照与该 word 的区别，测试容差不是严格误差界。
配对例 X=±1 与 X=0 对应 −log(cosh1) 与 0；平移加2、单点2.25及 η=1e−8 时 2−η/2 的小风险展开均正确。
协议 TV 界也成立：|E_p f−E_q f|≤δ(max f−min f)，平移使 min f=1 后得 |CE_p−CE_q|≤log(1+δ(exp(ηD_X)−1))/η。
其中 D_X 只属固定经验支持，不是总体支持；当前函数直接 count/N，因此不引入该 Q32 投影误差。

## 接线、测试与尚未通过的门

输出摘要绑定 scheme、model/state/action/target IDs、dataset/model/estimate/target/contract digests、N、η/value/weight_sum/全部 weights words。
source.synthetic=true 与 DENY_ALL 保留；内容摘要不认证 owner、不发行 policy，也不验证外部净费用/terminal/completion 声明。
controlled 在 0/K/2K/3K 的检查点共享既有取消/deadline，精确 K=2、budget=6 可达最后检查；budget=5 在第三遍历拒绝。
协议准确说明最后检查在 digest/构造前；来源 clone、目标构造和 hash 有界但不是已收费的 3K 单位。不能称硬实时返回或跨调用自动累计账本。
逐分支核六个测试的前瞻计数为 11 次成功 backup、9 次 backup 拒绝、11 次 target 构造拒绝；未运行它们。
包括配对损失、detached 修改隔离、精确 counts/Q32 分离、身份、缺支持、underflow/overflow 及 controlled 等价/取消，均针对真实剩余风险。
真实 Rust 编译、整个 crate 测试与格式仍待 ROOT；不得用本页替代其 stdout/exit/格式差分。
此阶段只实现固定经验 law 的固定 η 点估计；W/时钟/reset、canonical NDU、总体 critic 界、owner 接线、自然闭环收益及四模态训练目标仍未由此闭合。
