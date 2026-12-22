# 局部外部成本到神经边界与发放流：首次资格结果

本目录完成一个独立、局部、固定系数数学算子及首次真实本机验证。
没有重跑，没有改动原金融 HX、finite-renewal、CE 或其他已冻结源码/结果。
本次不是训练任务或运行速度基准。

## 1. 已实现并实测的链

原金融 b0、完整有限债务期限现金流、扩散系数、物理 reset=b0*exp(a)
与正 delay 均冻结。新的神经阈值是 b0*exp(c)，不会被写回债务定价。

| 接口 | 成本语义 | 输出与解析导数 |
|---|---|---|
| stationary | 全部未来 episode 共用独立外部 K | c、物理边界、最优值 U、折现总事件数 N；c_K、边界_K、U_K=−N、分段 N_K；可选真实 firing flow/count 与其完整 K 导数 |
| current_episode | 当前 K 与固定下一阶段续值 Q_next 独立 | c、物理边界、当前最优值、首事件折现；对 K、Q_next 的不同导数；明确拒绝完整未来活动请求 |

stationary 的局部导数包含 rho：
c_K=−gamma/(rho*Q)。current-only 固定 Q_next 时为 −gamma/Q。
这里 Q=E_ext''+gamma*E_ext'，不是 Q_next。

stationary 发放链同时更新 initial gap=x−c 与 reset gap=a−c：
flow_K=−c_K*(flow_initial+flow_reset)，累计事件数同理。漏掉后者会
实质改变导数，已由下面的负控检出。

c=0 以下使用明确的 ODE particular 延拓，不把已停止 equity 的零值
误当继续运行解。禁止免费 abandon 的控制合同不变；合法的负干预
续值没有被截成零。

## 2. 固定注册与首次运行

执行前已有 `PROTOCOL.md`、`cases.json`、候选、独立 oracle、qualifier
及 15 份相对路径源码身份。独立预执行审阅先发现并补齐了失败证据保存
和 risk trace 自报可能放宽检查的问题，之后才冻结 source manifest、
进行首次数值运行。没有用运行结果修改案例、门或输入域。

| 记录 | 实际结果 |
|---|---:|
| cost inverse 案例 | 42 / 42 |
| scalar state 案例 | 210 / 210 |
| stationary flow/count 时点 | 336 / 336 |
| 数值与接口一致性检查 | 2934 / 2934 通过 |
| 显式域拒绝 | 20 / 20 通过 |
| 两类负控的配置级门 | 6 / 6 通过 |
| 风险阈值 trace 行 | 6，保留两侧，未宣称双侧可微 |
| 异常 / 失败检查 | 0 / 0 |
| 实际总 wall time | 20.455919009 秒 |
| 首次运行退出码 | 0 |

时间包含独立 80 位 oracle、求逆和差分检查，不是候选算子的推理延迟，
更不是训练时间优势。

本次没有覆盖独立全成本 phase theorem 的全范围。预置局部 c 区间是：

| 金融配置 (m,liquidity) | a / tau | c 区间 | stationary K 开区间 |
|---|---|---|---|
| (.2,.01) | .12 / .05 | (−.015,.015) | (8.09074739,15.45234533) |
| (1,.01) | .2 / .1 | (−.02,.02) | (10.11636080,15.91446926) |
| (10,0) | .35 / .2 | (−.025,.025) | (10.57168381,13.78493382) |

每组采样 7 个固定 c 目标；由独立 oracle 生成成本，转为一次 binary64
API 输入，再以该精确 binary64 成本重新求 oracle 逆。上表不是对区间
每个实数输入都给出的统一误差证明。

current-only 的 Q_next 是每组独立高精度 E(a) 一次舍入后的固定正输入。
它的 raw cost bracket 分别为 (−2.27889831,25.91607741)、
(5.63361106,20.25788217)、(9.40422963,14.87517439)；API 还单独要求
K>0，因此第一组实际成本域取与正半线的交集。Q_next 非正或非有限
在本版本也被拒绝。没有宣称覆盖任意未来续值。

## 3. 实际误差

所有误差与原始参考均保留在完整结果中。归一化误差为
abs(actual−reference)/(1+abs(reference))。

| 量 | 本次最大误差 |
|---|---:|
| c 求逆绝对误差 | 4.47700377e−14 |
| 物理神经边界，归一化 | 4.42134850e−14 |
| 独立成本逆残差，归一化 | 2.69365319e−12 |
| 值/干预值，归一化 | 3.07788223e−12 |
| 独立 value matching 残差 | 1.19294664e−11 |
| 独立 smooth fit 残差 | 1.27716204e−10 |
| c_K，归一化 | 2.94581040e−15 |
| 物理边界_K，归一化 | 1.93919214e−13 |
| U_K，归一化 | 3.38620171e−13 |
| 风险量_K，非 trace，归一化 | 1.81391136e−13 |
| flow/count，归一化 | 1.58875817e−12 |
| firing density_K，归一化 | 7.33895512e−13 |
| cumulative count_K，归一化 | 1.68593239e−13 |

独立 smooth-fit 的最大残差出在短期限组 c 目标 .003 的 stationary
样本。候选沿用已有 smooth PriceProgram，并从连续模型 ODE 构造
E'' primitive；没有声称对所有内部浮点分支的二阶导数进行了逐指令
自动微分。此次只确认注册有限域内的逆、值匹配、平滑条件与导数误差
落在事先登记的门内。

### 极接近零值的相对误差未闭合

预注册 value 相对门只在 |reference|>=1e−7 时追加，其余行仍记录
相对误差并通过绝对/归一化门判定。这一限制不能藏在“全部通过”里。

例如 baseline、stationary、c 目标 0 的干预值：

- 实际：−3.815960995858125e−13；
- 80 位 exact-binary 参考：约 −1.124203473223507e−16；
- 绝对误差：3.814836792384902e−13；
- 相对误差：3393.368623427532 倍。

对应 x=−.05 和 x=0 的值行保留同类误差。原始成本已舍入为 binary64，
它本身也未必恰好等于实数 matched K0；数值 inverse/价格 primitive
的误差进一步影响接近零的干预值。本结果不宣称这些接近零值具备高
相对精度，也没有 clip、把它们改为零或删除行。成本边界与流的实际
导数检查仍按其独立门通过。

## 4. 负控确实发现被漏掉的路径

| 配置 | current-only 错用 stationary rho 的最大归一化差 | flow/count 漏 reset-gap 导数的最大归一化差 |
|---|---:|---:|
| short | .00359487623 | .11164610905 |
| baseline | .00472864731 | .06433577122 |
| long | .00693287802 | .04187520066 |

前者每组要求 >.001，后者每组要求 >.0001；均在预注册 time=8 的
后续 generation 情形保留原始负控行。这支持“成本输入→移动阈值→
重复发放”的链已实测包含 reset 的贡献，而不是只验了静态价格。

六个风险 trace 行分别是每配置、每语义 c 目标 0、x=0。qualifier
独立根据返回 c 与固定 x 判断 collar，不由候选自行宣布是否免除
双侧门；每个 trace 均保留 active/stop 两侧参考。风险量在阈值处
并不因价值 smooth fit 而自动 C1。

## 5. 身份与复现

完整结果：

`result_v1.json`，2554015 字节，SHA256
`ee3941b526c89c2edfb78e9812765c726af1474dc9c28b8f1a11d173c131a703`。

源码 manifest：

`SOURCE_MANIFEST.json`，SHA256
`efef73c9c31ac5a9d6ead1969bfffe7dbb76a02ef5add9b77c32b1acfd543cd2`。

首次运行后重新读取 15 份源码，全部 hash 与冻结 manifest 一致。独立
oracle 的递归来源 `verify_hx_stabilization.py` 和 exact-binary appendix
均已纳入，而不仅是本目录的直接文件。

在同一 math-root 布局中复现：

```bash
python hx_cost_boundary/qualify.py --expected-manifest-sha efef73c9c31ac5a9d6ead1969bfffe7dbb76a02ef5add9b77c32b1acfd543cd2
```

已有 result 路径会被 create-only 保护拒绝。复现实验应在新的隔离副本
执行；不能用带新计时的结果替代这里记录的原 SHA 证据。

## 6. 结论范围

本次闭合的是已证明局部模型的一个可执行算子及其有限域数值资格：
固定原金融现金流，独立成本能改变神经阈值，并通过两条距离路径影响
同一生成元的重复发放流。current-only 与 stationary 两种成本含义在
API、导数与负控中分开。

它尚未接入生产模型、CE、encoder 或多模态大模型；没有九金融参数的
全链训练导数；没有给任意成本、任意近零相对精度、任意时变输入或
自洽网络反馈作保证。全成本 phase 和严格域保持参数化的证明应独立
引用，不能计作本次新增的数值通过行。

候选额外返回的 value_x 已做源码代数审阅，但这批数值门专门验证
cost/continuation 导数，没有另对 value_x 作新的数值资格。不能把
“210 个 state 输入行”改写成“该额外状态导数也有 210 项独立数值验证”。

## 7. 独立保存证据审计

`HX_COST_BOUNDARY_RESULT_REVIEW.md` 已独立核对实际落盘结果。审计只用
stdlib 解析、SHA256 和 100 位 Decimal 重算已存观测/参考的误差门，
没有 import 候选或 oracle，也没有新 forward、fit 或资格重跑。

它重建了 42/210/336 的每个 roster key、2934 个门、每个 check 恰好
一次的引用、6 个 trace、105 条原始负控及 6 个组门、20 项拒绝，
并核对全部 15 份依赖及预审 5 源 hash。全部与已保存报告一致。

独立审计 `hx_cost_boundary_independent_audit.json` SHA256：
`80c348b77e1a492fe9aa3b3d5ac40d6ab428bc7e1a552e209d8b4ed85d0d0ea1`。
预执行审阅与结果审阅分别保留，接近零的 3393 倍相对误差和非零
smooth-fit 残差均写入独立结论。

