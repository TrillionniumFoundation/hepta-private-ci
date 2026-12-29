# 后续最小资格建议：只写设计，未执行

本文件不启动或授权任何资格，不修改原九案，不实现新的 exp/log。根正在独立实现严格 CE 区间层；应优先消费它经审阅的完整原返回，再做以下少量接口接合检查。不得把本建议当已冻结的运行矩阵或实际 PASS。

## A. 固定 π 与 γ 的必要性

两有效动作的归一概率各 1/2，真表与近似表同为 (0,1/4)，其余动作禁用。使用严格 CE 层包围 γ；要求其下端严格正。动作误差及孩子误差皆为零。把认证 γ 上端传入 `node_envelope`，direct 应只剩该上端，而不是零。这检验 fixed-policy 最优差距，不重复原同表 greedy 九案。

同组保存 q、支持、原 π 语义以及区间返回；如果测试的是保存 log 词，必须先规范化，不能直接把 raw CE 当此 γ。

## B. posterior 整盒包络与 Fraction 保守替代

中心表 (0,0)，归一概率各 1/2，误差 (0,1/4)。严格层包围
\(M=\log[(1+e)/2]/4\)，检查它严格大于单点线性平均 1/8、至多 1/4；同时包围中心与两边角的 CE，核双侧界。

当前 Fraction 接口只接受保守的 max-support 误差 1/4。检查完整返回不要谎称它实际计算了 M。此案例检验两层分工，避免“证明写 M、实现却被描述为精确 M”的误标。

## C. Stop 仅截断 policy 一侧

同一局部表可让 Stop 为近似最大值并固定 policy=Stop，故 γ=0。设竞争菜单允许 Stop 与一个 continuation；Stop 的 ε=0、L=0、children=()；continuation 的 ε=0、L=1/2，optimal-side 孩子误差 1/5，policy-side 孩子结构仍显式给出。

预期 `action_errors` 在最优比较侧产生 1/10，policy 支持上的误差为零，direct 仍为 1/10。随后只把竞争菜单也固定成 singleton Stop，direct 才为零。这是一个案例的两个合同分支；不需要重跑模型，也不把未执行 continuation 的 policy 支持扩大。

## D. 当前后置费/残差与 raw mass 是不同对象

复用 C 的动作误差，改变当前 critic residual 与共同后置费近似上界，检查 direct 不变而两侧 value envelope 变化；保持未来误差原字不变。这不是允许不同真实费用的两问题相减。

另由严格层用同一固定 q、支持及 raw log 词给出 W、b、raw 与 normalized CE。可选两个 active log 均为 0，以 W=2 的确切恒等作独立参考；再选均为 -1 以验证偏移可为负。不要给不精确的 log(1/2) 字冒充 exact normalized mass。

本组必须验证：改变当前共同 ζ 不等于取消仅 policy 侧存在的 b；raw 结果不能直接作为要求 γ≥0 的接口输入。两 context 的不相同 b 应经根 CE 处理，不能只相加或统一扣一个平均 b。

## E. 有限结构拒绝

只保留本新接口独有或接合相关的拒绝：support 不包含于 allowed；support 为空；only-Stop 菜单却传非零 γ；allowed continuation 无孩子；Stop 有非零 L 或非空孩子；局部误差含 float。

每个拒绝都应保全精确请求、原异常类型/文字及返回阶段，不能用宽泛 except 记“通过”。若根严格层的七案已经覆盖相同输入门，不再重复该部分。

## 全保留与结论边界

后续若获授权，应先冻结各案 exact Fraction/tuple 请求及严格层来源 SHA，逐案 request/return 先落盘再断言；tuple 与 JSON list 的投影规则显式记录。执行仅检验有限算术和接口，不认证 critic 的真实 uniform ε、所有比较域或 B2 的 IEEE 全图。当前本文件只有设计，没有代码执行、请求原件或资格结论。
