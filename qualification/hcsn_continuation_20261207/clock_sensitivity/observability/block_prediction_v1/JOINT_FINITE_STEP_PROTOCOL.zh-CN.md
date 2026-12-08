# 原GN方向的固定有限步联合门：协议 v1

状态：**候选协议/实现准备，未执行任何新试探**。ROOT 审源码和预算后
另给唯一执行指令。该协议不授权新的方向、结构、future或后续自发搜索。

## 1. 两个可证伪问题

1. 同一原方向和原最优head求解法下，较小的预定有限步能否避免原
   α=1出现的 L/mesh退化，同时保留实际J下降？
2. 五项 raw slope 的正/负与真实有限保护曲线是否一致，还是存在非单调
   或数值边界？不能把 raw sign 用作跳过任何点或任意α的依据。

这是已揭晓 TRAIN 上的工程机制试验，非新任务泛化、非盲cohort、非RSI。
推导与局限见 `JOINT_FINITE_STEP_PROOF.zh-CN.md`。

## 2. 冻结 roster、起点、目标、方向

原八点按 seed(930823,930827)→model(860201,860203)→
backend(hcsn,ordinary_linear) 顺序不变。每点来自已封原
`functional_K20_GN_BCD_TRAIN_v1` 的 initial 与 GN/direction；
initial绑定相同原K20最终manifest。方向只读取其原28×3
`mapped_direction` 完整字节，不求新梯度/曲率/Cholesky，不重映射或截断。

B28×3/A8×3×4/C2×4共188存储系数；原 Dₚ/Dₛ/q/u、λ=1e−4、mesh10
全部固定。固定basis时的104读出系数与原full904读出仅保留旧引用。
188不是严格有效自由度，GL(3)重参数化不被重复计为独立容量。

只解码两个原target数组、16个原native TRAIN视图，以及每点13个原
model/units/saved输出数组和1个原mapped方向，共130数组。
所有完整NPZ先SHA核验，再从同一字节buffer解码；未来数组不在清单。
最终byte/descriptor pins由metadata-only准备程序封存，实际读取前复核。

## 3. 固定五个新α，原α=1单列

新序列固定 `[0.5,0.25,0.125,0.0625,0.03125]`，来自原GN预冻序列的
未执行部分。每点按此顺序执行全部5次，目的包括记录保护曲线是否非单调。
任何一点先通过也不再更改本轮其余预定查询；数值错误按第6节停止该点。
所有8点/两backend完全相同，最多40次实际新trial。

原α=1的head和结果已揭晓，**不重拟、不算本轮新候选、不算新盲比较**；
只附为原始后验历史列。新候选选取仅在上述5个新α内进行，规则是最大
满足完整联合门的α，而不是事后挑J最低/某family最好者。
不新增中点、缩小αmin、更换方向、调λ/mesh/学习率或追加搜索轮。

## 4. 原数值核复用与保守联合门

复用固定旧 `block_math.py` 的 geometry/products/evaluate、rank-SVD/QR
运输、A-block `lstsq(rcond=None)`；不修改其数值实现。
复用 `gn_trial.py::one_trial` 的独立原起点、完整原返回捕获与原J门。
旧 `gn_trial_accepted` 只记原J门通过，本阶段另记 joint acceptance，
不得把一个计数冒充另一个。内层LAPACK全部成本包含fit实际wall/CPU。

每点先同点evaluate一次，逐数组与逐项核对原initial；失败不产生fit。
原与新baseline取逐项min作保守上界。每个trial必须同时：

- 原QR/rank/finite/同目标门通过；m为原有限负cached gradient·d。
- Jα同时严格小于原J₀和同点重建J̃₀，并满足
  `Jα <= min(J₀,J̃₀) + 1e−4*α*m`。
- `view0_L,view0_N,view1_L,view1_N,weighted_mesh` 每项不大于
  相应 `min(原baseline,同点重建baseline)`，正容差0。

所有门只看同一原TRAIN信息和完整实际FP64返回。raw slope不作门，
old eps_H不作保护界；不声称精确实数风险/统计泛化证书。

每次从原 B₀+αD 和原A₀/C₀开始；QR同时运输heads，slow保持后再A-fit。
每次失败、拒绝和成功的全部参数/残差/谱/计时先checkpoint，再继续。
最终只能选择固定最大合格α，若无合格点保留原状态并输出HOLD。
不是在candidate函数里默认采用数值结果；没有native publication。

完整五格都是有限成功返回（可以被联合门拒绝）才进行最终选择。
如果中途数值失败，即使更早有已通过的候选，该点仍保持原状态并
标为 `HOLD_NUMERICAL_STOP_INCOMPLETE_GRID`；其余未执行格明示原因。
已经完成的候选与成本不删除，不从不完整序列选择赢家。

## 5. 最大操作与完整监督账

| 项 | 每点上限 | 全8点上限 |
| --- | ---: | ---: |
| 新A predictive fit | 5 | 40 |
| 新B fit / 新方向 / 新梯度 / 新曲率 | 0 | 0 |
| 显式独立rank-SVD / reduced QR | 5 / 5 | 40 / 40 |
| 完整forward evaluate（baseline1+trial各2） | 11 | 88 |
| A-design RHS scalar label equations | 10,240 | 81,920 |
| A-design旧/新残差标签位置（各自） | 10,240 / 10,240 | 81,920 / 81,920 |
| evaluate标签残差位置 | 22,528 | 180,224 |
| 新teacher/future/encoder/kernel/cohort | 0 | 0 |

另外每次A solve有augmented前/后残差的二次归约；不能把88次完整forward
说成全部目标相关算术。88次prediction已选类别乘法上限61,095,936，
168次BA products已选类别乘法451,584；其他design/rank/QR/transport/
finite/identity/参数复制/标量门/压缩/回读都有实际计时与原结果。
这些计数不是完整硬件FLOPs；所有底层数值/失败开销包含总wall/CPU。

原两个target数组共2048scalar位置，配对dt是重复标签；本轮不增加
独立N。按所有原读取、全部40试探（包括拒绝）和原先792命名fits累积，
最多832；原block384最多424。不能只给最终选中head的一次fit计价。
上游curvature/QR/基底学习及原56+272+56 fits仍完整引用；UNKNOWN/
MISSING不归零。8点相同query预算不等于相同实际CPU，必须并列实耗，
不得只按fits数声称同compute净收益。

## 6. 失败、原件与执行边界

source/原完整NPZ/pins/runtime与原UNKNOWN目录守卫全部在任何fit前。
preflight失败保存已付读取；不重试原identity。一个point同点恢复失败，
或trial数值异常/QR/rank失败，保存partial并停止该point剩余α，其他点
仍按固定roster；有限J/保护拒绝继续下一个预定α，不修改任何参数。

每点initial、5个trial（如无数值停止）、final selection最多7 checkpoint，
全8最多56。per-trial raw cap2MiB、per-initial2MiB、per-final1MiB，
总原件raw cap128MiB；超界保留实际partial并拒绝，不丢大结果以凑cap。
每step编码可JSON化原值后create-only落盘/fsync/完整回读。
所有SOURCE/stdout/stderr/拒绝/partial/成本均完整归档。

metadata-only pins已封：17个完整NPZ共28,441,249 B，130个选中数组
共7,899,520原始B。TRAIN原完整SHA绑定全部125个ZIP成员；入口记录
全部成员名但只解码其中18个原TRAIN数组。其余16个原checkpoint的
完整成员名逐个与原RECORD索引全等。此项不新增浮点数据读取。

使用原ROG Python3.14.4/NumPy2.3.5、little-endian、单BLAS、CPU200%、
2GiB。最近同原key云观察仍Colab allocation_unknown/kernel0、Kaggle403；
本小CPU试验不创建/重发未知allocation/kernel。sourcepacket/argv/
idempotency_key与新create-only目录须另封；UNKNOWN只同key精确对账。

## 7. 报告不越级

完整40格或明确停止/未执行格全部报告：实际J三项、4风险+mesh、每项
原增量与数值量级、全部gate、谱/rcond、总cost和所选最大α。
原α=1专列历史，不隐藏它已知通过或失败的结果。

共同门可能ALL_HOLD。即使部分通过，也只形成原TRAIN上的研究候选，
`authority=UNANCHORED, adoption=HOLD, retention=NOT_ASSESSED`。
没有D结构发育、没有自动后代策略E，没有新任务或旧验证收益声明。
