# 吸收 Poisson 的实现边界与 runtime_hia 对接

## 明确选择的效用坐标

runtime_hia 已用消息确认的新目录是 runtime_hia_saturated_jump_adapter_v1，尚未冻结。原 runtime_hia_saturated_rate_adapter_v1 只是未执行的 critic/Itô 草稿，不是本模型实际 source 或输入准入。

拟定内部坐标：
- Ggross：已保存 hard joint。
- common = static_total[15] + critic。
- increment_m = dynamic_root + current[m] + terminal[m] − static_total[15]。
- G_mj（本证明通用名称）= Y_mj = Ggross_mj − increment_m。
- G_0 = Gstop_gross。
- 整个递归 ODE 作用于 u；最终值 u−common。

于是跳后外扣 common 正好恢复原分支 exact external net。原费用只扣一次；二次 rate cost 是另列的新模型参数。不能把这个内部坐标自动改成全净 G 后仍保持同一未平移 ρu+κu³。

## 可复用的实际输入范围

作者给出的旧小输入 locator 为：
ndu_b2_saved_word_domain_v1/actual_v1/INPUT_RESULT.original.json，
1,311,551 B，SHA256 1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a。

本片没有打开该结果、目标、数组或媒体，只登记已给出的 locator。未来 adapter 自己应全字准入原件，读取 shared 的两 development row，原 exact net Fraction/fees、4组 native input_words 的两个 raw weights，并精确归一。ρ/κ/A 若来自公开 JSON coefficients 的 binary64 重新编码，应保留“公开 F64 投影，不是新读 typed capture”的来源限定。frame/output/payload identity 绑定 opaque absorbing state，不恢复大 Frame、不调用旧 forward/native/score。

该表是 full-information development oracle。它不提供未见输入/七视频结果，也不构成部署可见控制器的观测。

## 两种 domain 角色

build_contract 返回：
1. optimal：I=[min(0,stop,全部G), max(0,stop,全部G)]；只保证最优 H 的 flow 不变。
2. all_policy：J=[I.lo−T(A+Cmax), I.hi]；覆盖固定自然单跳过滤内任意可测 Markov 策略的真实 utility。

dissipative feedback loss 必须检查 all_policy 的 2A·width≤1。不能把 optimal 的成功布尔值复制到它。若全策略盒过宽，可由 adapter 提供更紧但完整的独立证明；不能按运行轨迹采样范围替代。预先选择 lipschitz 增长界也是合法但更松的新保证类型；不要失败后自动切换。

r=0是等待而不是即时Stop。新的profile若允许立即输出，应有明确Stop分支及原现金位置；若所有时刻允许停止，须声明是否采用主稿的自治一维常Stop障碍简化。固定总预算与每时刻速率预算也不能互换。

## 源公式 API

source/poisson_bounds.py 仅依赖标准库 fractions，不导入风险/QP/ODE/模型。主稿允许一般有限标记；本源接口最多4模态、每模态正好2标记，匹配当前保存表计划。

- build_contract：精确payoffs/normalized weights/Stop、box+单预算控制几何、d/ρ/κ/A/T、外扣common；推导两个盒、K、M_H及门。它不证明原件来源，不解优化。
- fixed_schedule：预注册整数N，h=T/N；固定optimal单调门、hK≤1，不自动增点。返回剩余时间节点及最多2N endpoint solves、可选N centre solves的设计上限。
- moments_at：只在已声明共同域计算新a/v，并明确v是未中心化二阶矩。没有重放native、生成器或旧评分。
- h_from_solver：把同一u上真实原J上下界与已选可行witness的下界移到H，并给δ。不会把输入hash/形状当成上下界真实性证明。
- interval_euler_step：输入当前值区间与两个真实endpoint H区间，保留原输入、local remainder、相交前区间、与proved I相交后区间及width预算。
- point_error_step：已有point-update残差的单步有理误差公式。
- held_policy_loss_step：输入已选控制的同点δ、真实optimal值对anchor误差及固定hold步长；分别支持预声明dissipative/lipschitz模式。前者使用all_policy盒，后者要求hK<1。
- subtract_outside_fee：反序扣fee区间，系数1，不重新居中driver。

输入必须为真正Fraction；tuple/list不隐式互换。4096-bit门是本公式输入的有界表示合同，不修改旧QP的256-bit门或风险的192-bit精度。以上函数当前均未导入或执行。

## 未来固定流程

1. 首次solver调用前冻结实际输入全SHA、效用坐标、时间单位、T、N、控制集、偏好、common、ratecost、solver固定网格及资源，明确无即时Stop或其独立分支。
2. 原source+真实原件准入后，推两个先验盒；固定N门失败就保留失败，不能重取T、偏好或样本。复用旧primitive还须其原A/energy/word-size域全部通过。
3. 初始enclosure是[Stop,Stop]。每步先对两个实际端点调用同一个旧risk+原QP接口，保存所有原request/return和全局上下界；相同端点可按预声明复用同一返回。
4. 逐endpoint减本u的ρu+κu³。必要时与已证明的[-M_H,M_H]显式相交，保留未相交原返回；空交拒绝。
5. 保留interval_euler_step的完整返回，再验门并进入下一步。全过程N固定，不自适应。
6. 若要真实feedback保证，每步在预声明anchor（例如当前interval中点）另取同源可行candidate和δ，保存全部witness。anchor误差可用当前enclosure半宽。把该candidate在整个time cell持有，逐步累积loss预算。
7. 剩余时间表到日历控制的映射是 t=T−s，必须反向对应interval。全部finite-step policy、真实fees与末值区间保全；这里只输出数学设计，未产生实际policy。

每一个u都改变a/v，不得只做首节点优化后把旧witness套到其余u。源码无完整运行器，不承诺实际CPU/输出容量或成功；未来由root和adapter作者固定真正执行协议。

## 有限范围

同一真实common可以在同目标regret中抵消；不同Stop/entry收费不能抵消。积分/优化/IEEE原件误差只要没有真实覆盖，就不能把value界称整个生成器实际误差。source-only、local algebra或saved-law oracle的成功都不能代替新硬输出或未知状态质量改善。

