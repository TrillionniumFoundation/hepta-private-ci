# 固定 240×15 根 variance 菜单的实现合同

此件落实已经 ROOT 全文复核的 ROOT_VARIANCE_ZH.md；该理论文件及 ROOT_THEORY_REVIEW.json 都作为固定输入，未修改。新源码未执行、compile、AST 或 import。ROOT 是唯一 launcher。

## 原件和主链

输入绑定原 catalog/coupled matrix、旧下界核验、K16 tangent、独立 tangent checker、1920 inner variance 及零 LP dual 搬运的完整实际正常链。新 baseline 是 min(旧 B0−Dinner, 新 transported dual)，它覆盖同一原 P 上 sup Vν，尚未扣根 variance。

原360 occupancies、232E、2112F及32κ保持；不加入δ/γ/P15，不改三个profile或三种real lower。根box里的投影解仅作风险下界外松弛，不作可实现共享策略，不进入lower菜单。

## 完整计算顺序

1. 读取已证明的64个physical ν；读取原1920个mean字段并做64×2次min/max归约，不重跑节点variance polynomial。
2. 按原56个public groups构造整个mixture的均值/支持范围。下方差使用min physical ν，上方差使用完整支持的Bhatia–Davis式，含between-node项。
3. 计算112次L与56次U有理包围公式；其中56次L是U内部调用。输出112个端点，再用整数floor/ceil向外包围到2^-64。没有binary64 proof运算、R evaluator或inverse数值求根。
4. 每个context保留16个排序端点，重复端点不删除；生成15个闭cell，其中零宽cell照算。120个geometry全部保存。
5. 每context的30个原P21根顶点全部计算，每个根顶点的15个cell全部计算，即240 root laws、3600 rational quadratic minima。固定顺序context0..7、mask1..30、cell0..14。
6. 每个cell保存A/B/C、无约束critical m、clipped m、直接projection目标和二次式目标，两者精确相等。每个顶点的完整minimum再核weighted mean与28个pairwise variance项，共240次全identity和6720个pair项；保留全部argmin ties。
7. 每context精确min30得ρ；核ρ>0 iff STOP不在所有child interval交集。ρ=0也是正常结果，不能删掉此context或声称真实共享类可达到0。
8. 仅扣Droot=(2/75)sumρ，不再扣Dinner。保留三profile×三lower共九个gap，原非implicit上界不变。

## 15个完整输出

ADMISSION、INTERVALS、8份ROOT_CELLS_00..07、ROOT_FLOORS、BOUND_LINK、RESULT、RECEIPT、MANIFEST。每份context cell文件含全部30×15记录。共同dyadic端点控制分母，按context固定拆分控制单文件大小；不在运行后删case。

程序要求完整正常exit0、15件文件、manifest和postimages全部成功。部分产物或未知前缀不构成新证明，无自动重试。

## 预算与边界

延续25CPU/40wall、seal28/43、CPU30/31、512MiB、单文件1MiB、总产物4MiB、单核、nice>=15、45秒alarm及8192bit Fraction上限。全61原件4,163,836 B，joint input cap6,291,456 B。新科学菜单有限、明确；没有LP、模型、训练、共享头参数搜索或外部求根器。

已冻结理论证明的是这个向外dyadic interval-box minimum对原P的统一下界。它没有消除全72节点共享头的非矩形可实现性差距。若数值改善很小或为零，应如实保留并把主要后续工作转到共享头耦合，而非将局部风险项解释成全局最优闭合。
