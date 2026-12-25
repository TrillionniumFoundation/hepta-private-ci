# Encoder 状态误差界：固定核查实际回执

本包完成条件数学证明及十二个预定有理数检查；没有获得真实 encoder 的 Markov 充分性证书。新源先创建不可变 Git blob 并全文读回，再在会话中单次运行固定 JavaScript。没有 H、宿主程序、模型、AD、exp/log、RNG、LP、SMT 或 ref 写入。

## 数学新增

- 对同一有限受控公开历史树，给出终端条件支付、同菜单/优先级/剩余 rank、全部合法动作推前核相等的精确状态商定理。隐藏前缀支付通过总终端 Z 或原 \((\pi,\sigma)\) 保留。
- 证明 entropic 的尖锐 TV 模量 \(\Psi_\eta(S,\delta)=\log(1+\delta(e^{\eta S}-1))/\eta\)，其 \(\eta\downarrow0\) 极限是 \(\delta S\)。不假定 Torch/libm 正确舍入。
- 在逐历史/逐动作统一界及合法回拉条件下，累计值误差为 \(E_T=\epsilon_T,\ E_t=e_t+E_{t+1}\)，回拉抽象最优策略的损失至多 \(2E_t\)；抽象求解缺口另加 \(\tau\)。没有证明这些常数在真实 encoder 上成立。
- 给出 reward/next-state 联合律、风险倾斜、稀有观察、路径预算反例。相同边际或物理 posterior 不自动控制 entropic 误差；小 TV 不保证 hard path budget。
- conditional12 只约束一次根分区的完整策略选择，其固定表保留全部输入行。选中策略仍读完整原请求；它不需要、也不证明该 bit 是全部后续生成过程的动态充分状态。

## 单次实际检查

- 固定 12 项全部通过，原计划字段逐项相等；first_error=null，phase=complete，零重跑。
- rational_operations=321；integer_checks=3710；gcd_steps=1338；最大整数 30 bit；额外 comparisons=13；固定 literal vector_cells=87。
- 固定帽分别为 20000、100000、100000、4096 bit、256、512；结果 2487 B，小于 65536 B。
- 会话时钟观测 4 ms，仅本次解释器调用，不是性能结论。计数是公开源码中登记的有理/整数操作，不冒称全部机器指令。
- 原十项手算、1024 策略穷举、conditional12 与 Q32 原资格没有重跑。这里只重新使用旧有理算术前缀并运行新 E01–E12。

尖锐例 E01 的 moment 比值与界均为 7/4；严格正支持 E02 为 13/7 < 5/2。E06 保留同 \(\pi,d\) 而风险 posterior TV=3/5 的反例，完整历史/擦除 moment 分别 3/8、15/32。E08 相同 reward 与 continuation 边际的两种联合律给 5/8 与 1/2。E09 的 joint TV=1/1000，但该稀有观察后的 TV=1。E10 的期望物理成本 1/512 小于帽 1，仍以 1/1024 概率产生成本 2。

## 来源和审核范围

十四份固定 blob 共 210487 B 首末身份相同。正文、原代码与相关证明按 SOURCE_BINDINGS 的范围读取；其中原 67269 B conditional12 RESULT 只核完整字节身份及状态/范围投影，没有重新运算其数值证书。旧来源清单中更早的读取记录没有冒称本轮重新读全。

runtime_hia 对 TV 模量、极限、同菜单误差递推、2E 和正权倾斜界作了纯符号复核，未发现确定缺口；这不是新脚本或真实 encoder 的全面独审。

Encoder8 原冻结包保持，v10 的实际父 40 项先决尚未通过，因此本包不填 encoder8 运行成功。Root 后续报告的 Q32 实际资格不被倒填到原 source-only 文件。真实门控/encoder/调度及内部路径费用也没有由本证明消除。

## 文件与发布分组

正文 + SOURCE_BINDINGS 共 263 行；脚本 + FIXED_PLAN 共 305 行。其余清单与本回执独立小组，均低于 500 行。SOURCE_MANIFEST 保留执行前 actual=null；RESULT 与 REPLAY_RECEIPT 独立记录此次真实会话执行。原文不重写。

最小下一缺件是针对一个预先指定 encoder 和有限合法状态类，提供全动作联合核、原资源账本/支持门及统一误差证据；有了它才可填本稿的 \(\epsilon,\delta,S\)。行为拟合、Q24 特征距离、一次两格 LP 或某个 completion token 都不足以填这些常数。
