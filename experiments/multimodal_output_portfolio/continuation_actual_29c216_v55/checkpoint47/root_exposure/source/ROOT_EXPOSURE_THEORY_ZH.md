# 显式 root exposure：真实 forward 的最小后继

## 1. 原零导数与新任务

原 DS 源 bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758 的 root 只有 U=(1/4,1/4,1/4,1/4)，TA/IV 仅在最后 flow 可选。law 在本次 exposure 驱动物理状态之前求值；最后 flow 的孩子只能 Stop。将 hard 表固定时，最后 exposure 不影响本次 law、费用或孩子值，其条件质量导数严格为零。更改该最后层 alpha seed 不能改变这个事实。本包保留原源和这一结论，不修改 7787 witness 或 e322 finite actor training。

新实验仍固定 W、downstream94 head、μ=(1/2,1/2)、原费用及原稀疏两 flow/一次 reset 图。唯一新的控制位置是 root 的实际 exposure。root 只允许一个预指定 `flow:ROOT`，不同时枚举三个 root 动作；后续 U/TA/IV、Stop、reset 保持原义。

首包仅执行 forward 和独立保存消费。dynamic keep_live=False，动态物理反向、动态 VJP、W 更新都为零。成功结果仍须保留 gradient_actual=null、nonzero_signal_asserted=false。它不是一次共享 W 更新或可部署 actor 训练。

## 2. 输入域与来源

BINDING.root_exposure 有固定 schema、T/A/I/V 顺序、整数 denominator 与四个严格整数 numerators，以及共享两 row、本轮 release 前指定、更新数零的字段。令 d=2^k，4≤k≤20；n_m≥d/16，Σn_m=d；α_m=n_m/d。故 α 在 simplex 内部，1/16≤α_m≤13/16，且全部可由 binary64 精确表示。

默认待审点为 (5,3,5,3)/16；quarter 也合法，但没有提前认定其实际回归 PASS。只有一次预指定点，无自动换点、差分、搜索或失败重试。完整原字先由 metadata 读取保存，再产生 draft；root review 绑定完整输入身份。source_identity 为规范 JSON 加换行的 SHA256。独立 reader 从实际 BINDING 原字恢复 Fraction4 并重建身份，不导入 producer 参数解析器。

来源门只证明本轮参数已预先确定，不证明它与历史目标信息独立。旧目标已经暴露的边界保持，不声明新的盲测或泛化。一个不同参数点需要其真实新请求身份与审批，不能偷换同一已启动 key 的输入。

## 3. 真实依赖路径

每个 root 原子执行原四个 signed _drive，取得四份完整 F64(1,5) driven buffer。held 每坐标先做四个 RN64 乘积，再按 T→A→I→V 做三次独立 RN64 加法；不删零份额操作。root 使用 α；非 root 三种动作的 Fraction4 原字不变，仍执行全部四驱动和四 ActiveStep candidate。

held 进入原 q.step 的 16 tick，保留原 body、当前四数组、Rollout、readout/head cache。ActiveStep.forward 使用这个真实物理 cache 产生原四 candidate，再构造完整 current physical/cache/raw/output/history/cash parent。下一层 actor/kernel 从该 current cache、固定 root.encoded 与原模型 clock 取得真实 law。没有末端重新采样，也没有用旧档补造 live handle。

沿用第一层 atom0/15 才开放第二层动作的原限制。新成功门额外要求这两个非 reset 孩子均真实有 following law 和后续 flow；若收费/现金使它们不存在，本轮 FAIL 保全，不能把一个无后续依赖路径的图称为此新接口合格。

每 row 新增 actual_input 和 following_law_path 两个 retained record。后者保存 root 参数/root node、两 child 的 physics/ActiveStep/current、following-signal 完整 ACK。独立消费者继续核 recorder operands、16 tick、owner/W、current cache、四概率词及全部16原子 law，不把报告字段当独立证据。

reset 恢复 same-W origin physical/cache，继续保留当前 raw/output 和 entry/cash/history。因此 reset 后 origin law 不能被误称为保留了 root 的 physical exposure。这里强制验证的是两条非 reset 来源链。

## 4. 条件导数与不能声称的结论

在理想实数、固定合法拓扑、固定 policy、固定 hard 表的局部可微条件下，设 root 第 a 条物理/读出映射为 C_a(α)，其下一 law 为 p_a(C_a(α))，孩子值为 v_a。若该节点选 flow，其值含

    [G_{1/4,1/2}(p_a(C_a(α)),v_a) − flow_fee]/(5/4) − entry_fee − decision_fee。

因此有真实链式项 (4/5) D_pG · D_Cp_a · D_αC_a。D_αC_a 包含份额混合、16 步 q 状态与 readout；D_Cp_a 包含实际 actor/kernel。root 自己的 law 在 root held 之前计算，不能错加一条 α→root law 直接边。根值再经原 NDU 子值伴随累计后继值变化。相较旧最后层，该项不再由图结构强制为零。

这不证明实际非零。反例包括 root 选 Stop、两个后继都选 Stop、相关 law 的所有孩子值相同、kernel 或 q/readout 在相关方向导数为零、多路径伴随抵消、hard/IEEE 路径不处于可微邻域。非均分默认点不能排除它们。

本包不对 hard codec 求导，也不将 binary64 舍入计算当作已资格化的理想实数导数。未来 VJP 后继必须 fresh forward/live tape，保持完整一次反向消费和失败关闭，不能借本包 keep_live=False 原件冒称 live 梯度。理论层必须消费实际 Fraction4，不得写死 quarter。

## 5. 结构及资源计数

每 row 最大 flow contexts =1+2×3+2×3=13；每 context16原子，physical branches208；加 root 与2reset 得211 nodes；signal parents=1+2+2=5。两 row422 nodes/416 branches/26 contexts/10 signal parents/6656 q.step/1664 active candidates/4 resets。

每 row 原 Recorder 上界5376不变；满图实际结构调用数16+5×5+24×208+2×2=5037。每 row 两个新增 retained record 不增加模型/原 Recorder/native 调用。继续受262144 captures、完整失败写入及总容量硬帽约束，不以较小参数点假定必定完成。

原 ordinary B 回归另有18 nodes、256 q.step、16 active candidates、72 payload。合计上界440 nodes/6912 q.step/1680 active candidates/1760 payload/4 roots/16 common actuators。原规范费用不等于离线枚举成本。

五类、九个 static pair、dynamic/diagnostic、own children 与 optimal envelope 保持分开。原160 risk enclosure/320 square-root 帽不变。固定μ不变；ν只作同W诊断。ROOT不属于后续 static pair 的新增可选份额。原 ordinary J/H 的 B-after 逐词回归保留；一个 worker 的 HELLO+8LIN+8VJP+QUIT=18commands/8contexts 不变。新α不增加动态native调用，不修改原 J 严格门，不称联合W优化。

科学阶段参数校验结构上≤102次、Fraction构造≤408、参数source SHA≤35；科学输入 admission 另一次，metadata/reader另列。没有新增 q/model/codec/native 调用。

## 6. 独立保存消费

reader 独立解析输入、逐词核实际 α/held/current/next-law，继续完整读两个 physical parts、whole logical ZIP、全部成员CRC/SHA/EOF、真实 source前后、normal/start/status/logs、receipt、两生成seal和单次target release。自己的 RN-even 检查器用精确整数重建四乘三加，包含 signed zero；其原数值主体保留，仅把乘数域从三常量扩大到已验证 dyadic 区间。

输入记录必须先于 row 首个 primitive request。next-law ACK 必须属于对应实际 child cache。两 row 参数、生成seal、endpoint、完整RESULT须全部相接。成功只资格化一个明确点的真实 forward 和独立保存来源链，不资格化非零梯度、训练、参数最优、全图最优、Markov充分性或泛化。这里仍是原受限图，不是全818图。
