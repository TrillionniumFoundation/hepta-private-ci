# 固定五前向／一反向资格协议

## 1. 冻结问题

profile 为 `ndu.mm4.H2.full-vector.fixed-two-directions.recovered-v3`。同一中心 B2 shared owner、同两 development 观察、同原 23 块/kernel、同旧价格，固定五个 case：center、generator_plus、generator_minus、control_plus、control_minus。不得从 after 结果选择起点、方向、步长、频谱或输入。

定义固定、与目标无关的光滑终端

\[
G=\tfrac12+\tfrac1{16}\{\operatorname{mean}\tanh(L_{j,33})+
\operatorname{mean}I+\operatorname{mean}A+\operatorname{mean}V\}.
\]

文本只取原四个 editable position 的第 33 类；其余模态取原 actuator 的 selected positions。文本 logits 是当前 raw 输出，I/A/V 是当前已 tanh 的连续输出。故实数范围为 [1/4,3/4]。实现返回完整 definition、positions、terms、value 与四输出 cotangent。该函数不估计 Levenshtein、量化质量或真实任务损失；其改善也不构成新权重接受条件。

## 2. 真正受控状态与反向

每条边从父物理 state 出发，原编码保持，驱动为原 `_drive(encoded, drive_raw, mode, sign)`，运行 16 ticks，然后只做一次当前 readout/head。选中 raw 坐标为 `(previous + candidate)/2`；未选坐标 carry。完整 parent identity、path、state/trace、raw output、owner、kernel、critic、policy 绑定由原九核校验。

归一化负指数 CE 采用相同 retained log words 的两次真实 `_ce` 返回之差：

\[
\bar C(\ell,v)=C_{raw}(\ell,v)-C_{raw}(\ell,0).
\]

实数表达等于归一化 law 的 CE；F64 相减不是方向舍入区间，也不与旧 raw 指标逐字相等。value bar 是 posterior，log bar 为 `(prior-posterior)/4`。若 actor 与 value 共享参数，两路都反传；不能由固定 policy 的非扩张推出耦合全 Jacobian 非负。

两原子 C0 保持原负风险 `m-A*tanh²(Z)`。原 native 真实 weight/increment VJP、probability 两链和原 psi(state) 系数链均保留。`full_state` 已含 psi，系数诊断不再次相加。每条物理边反向一次；每节点 readout 一次；两行 root 的 initial/input 各一次。终端输出的 tanh 导数和未来 raw carry 不能重复使用。

## 3. 费用与共同域

P=1/2000；E=原 terminal-P；R=原 current；Cprep=原 static_total[15]-E。原资源/价格来源在两行一致，visible-copy 的 Cprep 可按行不同。

深度 2 为 `G-E`。决策节点 Stop 为 `G-E`；每个 continuation 的两个孩子先各扣 P，随后 C0，后扣 R，且仅 root continuation 另扣一次 P；归一化 action CE 后扣 critic P；root 最后扣 Cprep，再做归一化 equal-context CE。Cprep 不穿过 C0，terminal/modal/critic/entry 各只按此定义出现一次。该新 H2 放置不是把旧单层 raw 指标重命名。

固定共同 child/value 盒 [-9/16,1]。以 E<=1/100、R<=1/50、A<=1/4、P 非负给保守深度下界，再由 `validate_fees` 检查 `-E-2*(1/4+P+R+2P)-P>=-9/16`。终端上界不超过 1，费用非负。每个实际 node 仍须通过原全盒 C0 单调门及实际值域检查；一般未来深度、全 IEEE 误差或任意改变 psi 的共同域不因此得到证明。

## 4. 独立方向差分

h=2^-12。generator 方向仅前八个块激活，逐数组平坦偶/奇位置为 ±1/64；control 方向仅 modal_drive/critic_weight/critic_bias 激活，为 ±1/16。对原 box 边缘坐标，若任一对称端点越界，预先据中心参数字置该方向坐标为零；这是输入决定的规则，不使用梯度、目标或端点结果。其余方向不归一、不搜索。原 proposal 保留两个 raw/projection 返回，`clipped_words` 必须为 0。

中心完整梯度与两固定方向分别内积。中央差分误差门为

\[
|FD-\langle\nabla J,d\rangle|\le 2^{-20}+2^{-10}\max(|FD|,|\langle\nabla J,d\rangle|),
\quad |\langle\nabla J,d\rangle|\ge2^{-36}.
\]

完整方向、梯度、端点、分块内积、误差与阈值先保全后断言。这个经验检查不能替代独立的 C3 截断误差界、浮点误差界或整个网络所有方向的导数证明。任何一项失败，原结果与前缀保留，资格失败且不自动再运行。

## 5. 固定矩阵与计数

| 工作 | 固定成功数量 |
|---|---:|
| fresh N2 forward / N2 reverse | 5 / 1 |
| 当前物理节点 / 16-tick paid 边 | 730 / 720 |
| q.step / q.pullback | 11,520 / 144 |
| 两原子 native LINEARIZE / VJP | 360 / 72 |
| HELLO + LINEARIZE + VJP + QUIT | 434 命令 |
| 原 native callbacks（不含 stderr） | 1,735 |
| terminal provider 返回 | 730 |
| 原 raw CE / 归一 CE 节点 | 192 / 96 |
| readout reverse / candidate raw reverse | 146 / 152 |
| initial reverse / input reverse | 2 / 2 |
| 中心 hard bundle / payload | 146 / 584 |
| input / checkpoint named calls | 65 / 61 |
| generator named / 全 Recorder named | 18,518 / 18,644 |

中心每行 2,611 named，四端点每行各 1,662。原 callback 总数为 868 wire +720 scalar +144 reverse +2 start +1 terminal。每个 C0 聚合两个实际 sign 子帧；不能把 paid frame 数等同 native LINEARIZE 数。另有 typed snapshot、完整图和元数据回调，单列实际数量且固定上限 60,000；不冒称每个字段检查是一项独立实验。

中心的 static15 值仅复用相同根连续输出并按原每行 static15 费计算，然后同样归一化 context CE；不是独立训练的 Direct，也不新增 head/codec。未来真正训练须另立两臂合同：从同起点、独立参数和预算，Joint 全 11 块，Direct 仅真实激活的八个生成块、固定 mask15，控制三块冻结；原硬目标与同目标下界并列接受。当前资格不执行该训练。

## 6. 结束状态

正常成功必须同时满足：全部源身份、原输入/环境准入、固定 counts、所有 FD、native 正常 QUIT、完整 typed 与 payload 回读、所有 NPZ 字、两次 SOURCE 同字、三个完整归档及原正常进程返回。无候选导入、函数运行或预计 5/5 通过的作者结论被写入本 source-only 协议。

## 7. V3R1 执行壳修订

原 V3 只在 leader 仍运行时 killpg，不能闭合 leader 已退出但同组后代仍持管道的路径。V3R1 对已建立的 owned pgid 无条件尝试 SIGKILL，保留 ProcessLookupError 与其它失败；同一停止时刻起，排空和 leader 回收共用 5 秒 deadline。正常 EOF 后 leader 回收至多先等 5 秒，若超时再启动上述停止阶段。强制关闭不冒称 EOF；任一非 EOF、日志截断、回读/同步/清理错误均不能 PASS。math/readback wall、CPU、AS、normal 上限及科学矩阵不改变，这些清理时间使用既有 outer 7400 秒内的余量。没有执行新进程 fixture，当前只做源码/AST 及身份检查。
