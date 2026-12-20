# Fixed677d 双域有理 DP：独立数学 / 数值接口审阅

结论：最终源码 cb1ccd447f3ffb975d357022e7ebe825c786566f、INPUT 9ce26cab1a5cbf4e5eee37afd2f79a9bce754771、方法 20def4fac23a9abad3b52b90e8bf94e2d66d67e9，在本审阅的固定数据与有限菜单范围内无剩余数学或接线阻断。未执行候选、DP、exp/log、模型、AST、H 或 CI；没有实际上界、CPU、RSS 或完成结论。

## 阅读和独立证据

完整静读 879 行 SOURCE、101 行原/最终方法、INPUT、预算 ec6c1624979ab04135a8e58f484501b2478ac51a 和 PROCESS bedf06eaa4d62524290d318c815f560301f9f6be。原 e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 的 242 行从固定 failed59 ZIP 仅按字节读取，SHA 为 bedcbc9f…，没有 import/run。复用我独立 3847 核的 feature 包 2e7fe1423f10a20c11249ecf58888c4bcbf8b486：完整 raw history=64、完整 actor 输入=40，新增120等式；原 public 65a2 全字保持。本文对该证明是作者复用，对 runtime 的 DP 源是独立审阅。

## 核心代数与源码

1. split_matrix 保留每根45变量、49个 F 行；public 14 / feature 29个 E 行。feature 仅新增三个非 text 的同父等机会 sibling 约束。当前八根特征完全可区分，逐根条件质量核不乘全局先验；115共享权重仍是受共享参数约束的子类。
2. minimal 的 low+Σ(v−low)/16 等于 (Σv+11min v)/16。最低index的极点 counts=(12,1,1,1,1) 只作为 D16 松弛 witness；代码不声称可由NN实现。
3. modified=c−λQ，λ≥0。joined 子节点先平均两个五维向量，再取 min；非 joined 独立求值后平均。alias 行 u+−u− 的自由乘子为 (v+−v−)/2；两份 flow=min(avg)，两份 minmass=avg−min(avg)。子列为 v±，根列负贡献恰为 −t(avg)。根同式与 quality λ 合并后，45个原矩阵列等于 c−，目标为 λκ+Vλ。
4. verify_dual_and_witness 独立遍历原稀疏 E/F 累加列和 RHS，要求列与目标精确相等；再验证 witness 的 flow/minmass/alias，以及 lowercost−λ·(mean−κ)=dual。witness floor 可失败，实际 residual 和四行布尔保留；它不是已接受策略。
5. root modified continuation 可以为负。已指出原方法“正的 continuation cost”不成立；最终仅删“正的”，dad0a8d26c7dbdcb9d9c3875748cfe3f73e74b1c 正反全文恢复。源码未依赖其正号、未修改。

## 同 CE 缓存和区间方向

原584原子、8192总count、η=1、continuation=0、共同中心2662452046/2^32及408种 reward 均在 admit 中完整重建。原 κ 来自95899/6d982，当前生成器仍677d/c836；32行重建均值与已保存恢复记录一致。代码不读取 dev，不把另一生成器的下界代入本上界。

每个 reward 的 exp_negative 仅缓存一次，其结果与原函数重复调用的值相同，work字典只计量，不进入数值递推。原指数范围 max833634973/2^32<1/2，不平方；40项最多408×40=16320（零参数少计项是原行为）。baseline partition 两端和 CE 两端四值全部要求与原报告精确一致，而非只核摘要或声称 metadata/work 相同。

条件 cost 系数不含1/8；全局仅在八根 D 求均值时除8。以 log下端得到 J上界=a−log下端(L)，减当前677d CE下端给同Q32 gain上界；未量化改善的界再加2^-32，不能减错方向或拿来改原接受门。L≤当前可行 baseline 的 lower-coefficient cost 是必要一致性核。每根 max(public证据,feature证据) 仍为有效 feature 下界，来源单列。

log2一次、baseline两端两次、两域zero两次、两域final两次，合计最多7调用/672项。源只动态载入固定 interval 模块；没有执行原M/T/codec或solver库。

## 有理位长与有限工作边界

独立对冻结叶质量和32 κ 作整数 LCM：D=3377596642099200000=2^21×1610563584375，62 bit。设 H0=lcm(2^192,256D)，其 bit 长233。单列末机会均值再加1个2因子；joined平均再加1个；child t、根 t分别最多加4个。因此每根 DP 值、乘子可取共同分母 H0×2^10（243 bit）；八根平均最多 H0×2^13（246 bit）。

叶quality/κ∈[0,1]，每个非text λ≤65536、合计≤196608，modified action cost∈[−196608,1]；min/平均均保持此范围，slack、alias、原列累加和witness校核可统一宽界为绝对值<2^25。因此上述保留有理数的 numerator 可用271 bit 宽界，低于512。此论证只适用当前固定矩阵、有限 λ 菜单及源码包装的 Fraction；不是任意连续 LP 解、Python临时整数或RSS界。原e51内部独立4096bit限制保持；其 log返回192bit网格再回包装函数。

执行顺序确为两域各八根全部zero，发布zero界后才3×26×8×2=1248个非零菜单调用；总1264。每坐标固定其开始时best的其他坐标，只有精确D严格增加才更新，不冒称遍历连续λ。未完成验证的调用不能进入best；dp_calls是进入次数，完成日志/已保存证据另论。源采用一个8,000,000 work、150CPU/165wall协作预算，停止后只保留已逐列核过的证据，不补做log。已有zero界、有限搜索完成和最终log完成分开记录。

PROCESS明确本地 exec_command 无独立timeout字段；175秒是源码从main（stdlib导入后）设置的绝对强退出，不能冒称已安装180秒外层watchdog或cgroup。本文未派发该请求、未核实际环境或完成时间。完整I/O与出版资源由ROOT另审；只核了与数学调用有关的计量、失败前缀和4,083,712 B声明cap加总，不把静态上限等同运行成功。

## 交付范围

随附46项独立身份/纯整数/文本检查和上述手推。原“continuation为正”错误及唯一修正保留。未计算任何新exp/log/DP值，未选择新λ或NN权重；actual上界/gap/CPU/RSS仍未知。候选的严格数学验证结果不等于共享NN最优、当前训练通过或部署采用。
