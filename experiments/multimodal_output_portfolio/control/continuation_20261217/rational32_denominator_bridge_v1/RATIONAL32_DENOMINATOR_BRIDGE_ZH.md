# Signed32 原有理 floor 的精确分母桥：证明、实际有限数据及最小接口

## 0. 结论与状态

每行使用一个固定正分母 \(D_r\le2^{96}\)、signed i128 分子和原 physical Q16 概率，可以完全避免把原有理 floor 偷换成 Q32 阈值。原效用仍由现有 monotone Y/Z 的 Q32 接口计算；本稿没有改已推 c55ae4afb97681fba69ea9114c91cb8082e2d5ed 或运行中的源码、训练门、参数、实验资源。
实际两组固定训练树的所有下述已保存后缀均值，存在 62 位共同分母；固定 H2/D16 目录的更保守充分分母连同可选 1/8 初始混合也仅 75 位。这个结论闭合数据表示缺口，不证明提供的 terminal quality 就是真值，也不证明共享网络或 Bellman 优化已实现。
仅执行本地已保存 ZIP 的 JSON/Fraction、整数、字节身份计算。没有调用模型、codec、actor、exp/log、solver、AST、H、CI 或写 ref。

## 1. 原始证据及不变的比较起点

原 32 个阈值全文为 Git 9f25a11a0e0d1a8afb095de0cc92a9ab815aa225，绑定原 checkpoint 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2 / functional 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664。
当前保留 checkpoint 是 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 / functional c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1；实际恢复 decision 1d846fa95630b6f50b1f3237410224ecf742d558 与 quality 781de3db4ea14e23226ce5e933656cdaec16e2c9 给出其 COMMIT。没有把当前较高的 audio 均值重设为旧 κ。
读取本地 originals_59_failed_prefix.zip.xz，SHA256 27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130；反解原 ZIP 23,360,175 B / SHA256 ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67。manifest 517e156e99424ebc154893fcdf105968db73d5c2 的 complete=false 仍保留。
使用其中 train_baseline/tree_00..07 与 train_candidate/tree_00..07。16 件各自完整 bytes/SHA 对 manifest；baseline 仅将 bundle.name 恢复其 child-relative 旧名字后，八件完整 canonical JSON 与原 Q3 tree pins 全同。此改名仅用于身份比较，没有修改原件。
第一版 data reader 误给 bundle.name 加了父层 calculation/ 前缀，身份断言拒绝后已按实际 W 记录纠正并重新核八件全字；该 reader 负记录保留。失败原 job 未改判；接受身份另由完成的 recovery 原件支持。

## 2. i128 精确局部核

记 \(S=65536\)。行 \(r\) 的共享分母为整数 \(1\le D_r\le2^{96}\)，父承诺 \(k_r=b_r/D_r\)，子承诺 \(k_{ir}=a_{ir}/D_r\)，且 \(-D_r\le a_{ir},b_r\le D_r\)。
原 joint law 给整数 \(p_i\ge0\)、\(\sum_i p_i=S\)。应精确计算
\[
 E_r=\sum_i p_i a_{ir},\qquad N_r=E_r-Sb_r,\qquad
 \sum_i\mu_i k_{ir}-k_r=\frac{N_r}{S D_r}. \tag{1}
\]
所以局部行通过当且仅当 \(N_r\ge0\)，无需除法、截断或舍入。原子个数仍由现有接口限于 128，绝不重新归一化错误概率。
每项绝对值不超过 \(S D_r\le2^{112}\)；因 \(p_i\ge0\)，任意累计前缀的绝对值也不超过 \(D_r\sum_{\rm prefix}p_i\le2^{112}\)。
父项同界，因此 \(|N_r|\le2S D_r\le2^{113}<2^{127}-1\)，精确分母 \(S D_r\le2^{112}\)。全部乘加减仍用 checked i128；先拒绝越域，再转换或相乘，不能先做可能溢出的 abs/乘法。
这些界不允许有负概率、未归一概率、分子超域或非法 D。也没有把 32 行相加成一个总行；32 个条件独立核。

## 3. 何时能精确嵌入：必要充分条件与有限深度

对拟表示的有限有理集合 \(\mathcal V_r\subset[-1,1]\)，将每个数约成互素 \(n_v/d_v\)，取
\[
 L_r=\operatorname{lcm}_{v\in\mathcal V_r} d_v.
\]
存在指定分母 D 的无损表示，当且仅当 \(L_r\mid D\)；最小正分母正是 \(L_r\)。证明：互素性给 \(Dv\in\mathbb Z\iff d_v\mid D\)，逐项取合取即得。存在本接口域内的分母当且仅当 \(L_r\le2^{96}\)。
direct 集合可包含原 κ、所有终值 q 和指定 suffix 均值；signed 集合则包含 \(F_{cm}=1_{\{C=c\}}(q_m-\kappa_{cm})\) 的指定条件均值、零和所需初始混合。两类最小分母一般不同，不能把某类的 LCM 冒作另一类结论。
固定 D 并不自动对任意 Q16 平均封闭。例如 D=1、两个数 0 与 1、各半概率，平均为 1/2。局部式(1)可精确比较但不能强行把输出 E/S 投回整数 numerator。
若要跨多步使用同一 D，先对全部拟用节点的精确均值作 LCM；或给出有限深度的充分分母。若所有相关条件核确为 Q16，深度 H、终值与 κ 分母均整除 B，则 \(B S^H\) 充分，可能超过 cap。
当前固定 H2 目录中，每次 generation 的策略分母 16、创新条件概率 1/2，最多两次，故 \(B\cdot32^2=B\cdot1024\) 足以承载该目录任意 D16 策略的各 suffix 值；可选 uniform 1/8 初始混合再乘 8。提前 STOP 的较小分母整除同一界，不新增物理时间步。
这里 B 含该固定目录的全部 terminal q 和原 κ。本稿没有枚举全 D16 策略，因此称充分分母，不称全菜单的最小分母。 该界分别适用于这两个固定生成器目录；没有授权在一条策略中拼接两生成器，也不覆盖允许任意实概率的连续凸包。
隐藏历史合并时的后验归一化可引入新的奇数分母。原根/chance 概率是 dyadic，不保证任意压缩公开状态的条件核还是 Q16；必须用真实联合 belief 计算，或明确拒绝该接口域。不能以本 H2 分母界替代一般后验、改变生成器、任意时深或连续总体证明。

## 4. 实际 32 行的有限集合与最小分母

每个 checkpoint、context、modality 均从保存的 73 叶/9 决策节点/8 首步分支得到：73 terminal q、1 root 均值、8 h1 suffix 均值、5 root-action pre-chance 值、40 h1-action pre-chance 值，共 127 项。
direct 每个 checkpoint 另纳原 κ；signed 对这 127 项减 κ，另纳零及该 context 的 virtual pre-root \((\bar q-\kappa)/8\)。其他 context 的该 signed 行值为零。两组目录合并后取每行 LCM；这不是重新解码媒体。
所有 text 的 direct/signed 最小 D 都是 1。image/video 的两种最小 D 相同。下表列出其余值；audio signed 列包含上述实际 1/8 混合项。

| context | image D | audio direct D | audio signed D | video D |
|---|---:|---:|---:|---:|
| P06_02 | 51137740800 | 17591649177600000 | 17591649177600000 | 204550963200 |
| P09_01 | 12784435200 | 17591649177600000 | 70366596710400000 | 204550963200 |
| P14_03 | 51137740800 | 17591649177600000 | 35183298355200000 | 409101926400 |
| P08_25 | 51137740800 | 17591649177600000 | 17591649177600000 | 51137740800 |
| P15_11 | 12784435200 | 8795824588800000 | 70366596710400000 | 102275481600 |
| P16_02 | 6392217600 | 8795824588800000 | 70366596710400000 | 409101926400 |
| P12_05 | 51137740800 | 17591649177600000 | 70366596710400000 | 204550963200 |
| P22_105 | 51137740800 | 8795824588800000 | 70366596710400000 | 409101926400 |

32 行共用一个更简单的 D 也可行：direct 与 signed 各自的全行 LCM 都是 **3377596642099200000（62 位）**。这表示所列有限两目录，不表示当前 Rust 已接受该新类型。
B 通常等于表内 direct D；例外只有 P16_02 audio 的 B=4397912294400000、P22_105 audio 的 B=1099478073600000，后缀加权才使其 direct D 更大。
逐行 \(B\cdot1024\) 最大 64 位；再乘 8 最大 67 位。若全 32 行统一一个充分分母，H2-only 可取 **3458658961509580800000（72 位）**，含可选 1/8 初始混合可取 **27669271692076646400000（75 位）**；均低于 \(2^{96}\)。
保存树内所有 root 均值由 leaf counts/1024 重算，并与原 recovery quality 的 64 个逐行数、candidate decision 的 32 行逐项相等。baseline 32 行都等于原 κ；当前 677d 是 text/image/video 共 24 行等号、audio 八行正余量。
每一组的八个完整公开 root history hash 各不相同；每个 context 的公开 h1 hash 到逐行均值登记都保持一致（共 512 个标量登记，若 key 重复即核相等；不称 512 次实际碰撞）。此事实仅覆盖这两个保存目录，不授权未来按隐藏 ID 拆不同策略或不同承诺，也未证明哈希本身携带真实语义。

## 5. Q32 替代为何不能声称等价

原 κ 只有 8 个 text=1 可精确乘 \(2^{32}\) 成整数；其余 24 个阈值都不能。将 κ 向下舍入会弱化原 floor；把承诺统一向下舍入则可能将原等号判成负，不是同一个可行域。
本次另对同一 16 个保存树做精确纯数据反核：先在每叶计算 \(q-\kappa\)，再取 \(\lfloor2^{32}(q-\kappa)\rfloor/2^{32}\)，最后用原叶 count/1024 求均值。
95899 的 24 个非 text 等号全部变负；677d 当前 24 个等号中，16 个 image/video 等号全部变负，8 个 text 仍是精确零。八个 audio 当前正余量仍为正。这不是改动已运行门，只展示有损嵌入的真实反例。
例如 P06_02 image 的精确 signed root 为 0，逐 terminal 向下 Q32 后均值为 \(-43/1099511627776\)；P06_02 video 为 \(-443/2199023255552\)。完整 64 行保留在数据报告。
若承诺的物理条件均值已经确定，用原分母式(1)可保留这些等号；以数值误差容忍带替代则是另一协议，不能追溯称等价。

## 6. 最小未来接口与现有义务

建议独立版本的数据字段为 row_denominators[32]（精确整数，1..2^96）、parent_numerators[32]、每个现有 joint atom 对应 child_numerators[32]，并显式绑定 row=(context,modality)、原 κ 有理字串、floor scope、初始 prior/观察信息、固定 source/checkpoint/完整 law 的 semantics。
外部 JSON 的大整数用十进制字串或 lossless 整数解析；不经 binary64。所有子项在同一请求共享每行 D，不接受逐原子自行换分母后只比 numerator。跨请求组合须共享同一已绑定行语义/分母，或先无损转换并重新证明 cap。
局部返回 E、N 与准确分母 S D；不要将 E/S 当 i128 numerator，也不把 margin 强制转回 Q32。允许负 signed promise，范围仍只是声明的数据域 [-1,1]。
原 monotone 请求、continuation、law、费用与 utility Q32 完整保留；不重新实现或弱化其概率、moment、维数、费用与错误优先级。对正常 native 校验失败，不能先凭 promise 算式返回成功。
同一公开 successor 的承诺向量与**原 continuation**必须相等，不能减掉隐藏 right fee 后才比较。successor bytes 总数沿原 4096 界，先 len/checked_add、再借用比较，不为检查而 clone 无界输入。
\(\mu_i>0,\Gamma_i=0\) 的子项仍完整进入式(1)；零 tilt 不豁免质量义务。\(\mu_i=0\) 的未知/待定 fee、原子形状及其他 native 证据仍按旧接口拒绝，不能因零质量跳过。
结果保持 DENY_ALL、无 owner/生产路由写入，四项真实误差仍 None；不得从整数算术精确推出模型、critic、终端真值、连续人群或实际费用来源已验证。

## 7. 从局部数据到 32 个原 floor 的范围

在已声明 finite public history、同一 physical law 下，若终端 signed 值真实满足 \(F_{cm}=1_{\{C=c\}}(q_m-\kappa_{cm})\)，且提供的可测承诺在每步满足式(1)、终端承诺不超过 F（或明确的公开条件期望终值），则有限塔式递推给 \(\mathbb E F_{cm}\ge \mathbb E K_{0,cm}\)。
若每行 \(\mathbb E K_{0,cm}\ge0\) 且 \(P(C=c)>0\)，即得原 conditional floor。反向取真实条件期望即可，但必须能无损落入本次声明的分母/范围/公开别名域；不存在可表示分母时，接口应报告域不足，不能否定原数学可行性。
固定公开初态与 population 初态采用原有不同 scope；非平凡公开初态只在明确总体模式下允许可测 K0 分配后求期望。相同公开信息不能按 hidden ID 拆 promise。没有另加正 Δ 的审计步。
这里的终端真值、条件 law 与可测性前提并不由本地分子验证器生成。当前保存数据只验证记录中的有理 quality/counts 与原 κ 的精确接线，不是媒体重评分或真实总体证明。
共享 NN 的所有参数仍跨节点耦合；无损 promise 数据表示不授予独立逐节点拼接或全局最优性。当前 CE、32 κ、dev 选择规则和科学接受条件全部不变。

## 8. 交付与验收边界

本稿附两个实际运行的纯数据 reader、完整分母/舍入报告与独立 BigInt 交叉核；它们不加载任何科学源码。分母表的最小性来自有限约分分母的 LCM 定理及精确 Fraction 计算。
未来若获准实现，应首先在新 request 版本中复现式(1)的边界、相同公开 successor、μ0/Γ0、原 native 拒绝、输入不变和严格身份测试；当前没有新增 Rust 源、编译、测试、CI 或部署结果。
数据报告 Git fd37e482bc99979383e3c9676fb6a8616d2e38c3；302 项身份/整数/记录交叉核 Git d8672e3d13b7927c6dcd21d9cc317fdd596ef14c。这些是数据与接口证明的检查数，不是模型/优化试验次数。
