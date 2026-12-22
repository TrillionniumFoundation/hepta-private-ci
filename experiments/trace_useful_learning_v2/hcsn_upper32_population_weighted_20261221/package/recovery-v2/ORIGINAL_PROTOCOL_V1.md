# 冻结协议：round 0 人口加权与有序带符号传播的只读分析

唯一分析 ID：`upper32-population-weighted-readback-round0-d01ae8c518bc-v1`。只读 `upper32-native-population-round0-d01ae8c518bc-v1` 的已完成输出及原两套诊断。不得再次调用原生 forward/law、生成候选、求目标、回归或训练。先冻结本协议/源码/输入 pin，再执行一次；失败原样保存，不调常数后重跑。

## 1. 已有输入和入场条件

范围固定为原 round 0 全部 8 候选×32 样本×4 upper×80 转移，不按结果选例。新观测有 32 baseline forward、256 candidate forward、2560 forced law step；原 304 项一致性检查全部通过，其中原 features/logits、forced design/drive 与原 saved feature error 均逐位一致。这些原生调用是前一个任务的成本，本分析不重复计算、不重新计作零成本取得。

固定新观测 `RESULT.json` SHA `c0efa37cdd13706fcf52aea9a620fdfc32571a5d7d96e56c830f93ad3c375c09`、`OUTPUT_MANIFEST.json` SHA `79eee51cee775782ec15f1f4f168ca185385f44c5127c5d6346214f6c2767884`、parity SHA `c06bafd31d9c8cbb58ecd2a173f9cc961dcc02c412184ec8bbcb18f453c189a4`。完整输入清单另记于 `FREEZE.json`；不复制 57 MB 原生数组。

其他固定输入：原 residual V1 的 round_00.npz、原参数 `INITIAL.f64le`、其 constants；已完成 improved V1 的 constants 与 round_00.npz；新原生 `effective.csv`、reference/candidate state/step、原 manifest。脚本先核 pins、native 成功/计数/下层逐位一致、有效域、参数/样本顺序与 saved residual 的绑定。旧 residual 直接读取，不重算；必须先确认本轮 reference 的设计/drive 与原输入逐位相同、native effective 与原 saved installed theta 逐位一致。

本分析完全固定使用改良 V1 的 `L_C_unchanged`、`L_P_new`、Call/Risk 半振幅，不重新拟合或搜索常数。保留其精确实数、非负单位人口、共同 lower 轨迹前提；原生舍入与近单位质量仍不是这些数值条件的严格实现证明。

## 2. 路径条件下的 forcing 分解

使用已审阅推导中的列向量与时间顺序。旧参考人口为 `reference_state[:,t]`，候选/参考速度为各自 `step[:,t,velocity]`，reset 边界为各自 `state[:,t+1,boundary]`。`age0` 取旧态，不能取下一步。

设 `Ha` 的首项为 `a0+a1`，内项为 `a[j+1]−a[j−1]`，末项为 `−a38−a39`。在全部 81,920 个候选/sample/cell/step 上计算：

1. `f_v = dt/(2h) * (v−v*) * H a*`；age 分量补零。
2. `f_reset = age0* * (deposit(b_next)−deposit(b*_next))`；age 分量补零。
3. `f = f_v + f_reset`，保留符号。
4. 原最大列条件界 `max(.25*abs(dv), 30*abs(db))`。
5. 质量权重界 `.25*A*abs(dv)+30*age0*abs(db)`。
6. 空间/精确 reset 范数界 `gamma*abs(dv)+age0*norm1(d−d*)`，其中 `gamma=dt/(2h)*norm1(Ha*)`。

这里的实际 `dv`、`db` 已包含自由轨迹信息；这些量是后验路径诊断，不能与仅看残差的先验 majorant 混为一谈。

实际参考质量不人为归一化。精确实数一般质量下，第 5 项满足 `<= max-column * (A+age0)`；只有单位非负人口才可进一步去掉该质量因子。报告实际质量缺陷、非负性、zero-mass defect、各项逐例/逐步比率；0/0 的比率记 null，不给有利的默认值。

## 3. 有序、带符号传播与浮点余项

根据固定原 law 建立作用在 48 维向量上的分析算子 `T(v,b_next)`：active drift/diffusion、age FIFO、age0 B3 release、反射后的 top return，保持源码加法顺序尽可能接近。它是**从保存参数形成的显式分析转移作用**，不是调用原 native law 或重新生成自由人口。

初态误差为零。分别推进：

```
x[t+1]       = T[t] x[t]       + f[t]
x_v[t+1]     = T[t] x_v[t]     + f_v[t]
x_reset[t+1] = T[t] x_reset[t] + f_reset[t]
```

这是 `sum_s T[t−1]…T[s+1] f[s]` 的顺序计算，不使用平均 T、不倒序、不枚举全部路径。保存总 `x` 的完整 48 维时间轨迹，另保存两个通道的完整最终向量与每步范数。

同时从原记录得到 `e_actual[t]=p_candidate[t]−p_reference[t]`，记录

```
nu[t] = e_actual[t+1] − (T[t] e_actual[t] + f[t]).
```

对每步还比较 `f` 与 `(T[t]−T_reference[t]) p_reference[t]`，以及 reference 原生下一人口与分析算子的结果。所有差异/质量因子保留，不能将接近零的 binary64 残差说成严格恒等或区间证明。

实际抵消分成：同一步的 `norm(f)/(norm(f_v)+norm(f_reset))`；历史通道的 `norm(x)/(norm(x_v)+norm(x_reset))`；总历史forcing的 `norm(x)/sum_s norm(f_s)`。这些只是定义好的范数诊断。它们没有提供因果干预，也不能把实际反馈速度当成尚未执行候选的可知输入。

## 4. 固定三种 residual-only majorant

为与旧负结果有逐例可比性，另用原 saved residual、原 installed theta、原固定 gap/oscillation 常数与**仅参考**人口生成三种事先指定的非负递推。该部分不读取自由候选人口来收紧系数；自由轨迹只在结束后核对是否落在界内。

设 `S=span/4`，

```
A = 2*abs(self)/span + gain_C*L_C + gain_P*L_P
G = gain_C*K_C + gain_P*K_P
alpha = 1−dt*rho + dt*rho*S*A
lambda = dt*rho*S*G
eta = dt*rho*S
a_v = rho*(1+S*A); g_v = rho*S*G; e_v = rho*S
B_next_raw = alpha*B + lambda*E + eta*abs(r)
V_raw = a_v*B + g_v*E + e_v*abs(r).
```

三种固定版本均从 B=E=0 开始：

| 版本 | 递推 |
| --- | --- |
| `mass_linear` | `B_next=B_next_raw; E_next=E+.25*A_ref*V_raw+30*age0_ref*B_next` |
| `spatial_linear` | 上式速度系数改为 `gamma_ref` |
| `spatial_state_cap` | `B_next=min(span,B_next_raw)`；`V=min(2*rho*span,V_raw)`；`E_next=min(2,E+gamma_ref*V+age0_ref*min(2,30*B_next))` |

这些 cap 属于理想概率域的物理直径。实际 native 近单位质量和数值舍入不会被默默修成理想输入，也不因此获得 native 严格资格。新系数仍有 `E_next` 中的原 E 项；本协议不预设其收缩或足够下降。

保存三种完整 `[8,3,32,81,4,2]` 递推轨迹、feature bounds 与 cap flags。features 的前四维用 post-step B 的均值乘 `2/span`，后四维用 terminal B 乘 `2/span`，与原 profile 对齐。

## 5. 固定头预算与逐例比较

直接读旧 `budget`、实际 feature error、旧 original/improved bounds。使用改良 V1 同一 `bound_upper` 数学表达式：固定 head 在 reference features 的 softmax 梯度线性项，加 logit range²/8，和全局按标签 logit-difference 线性界取小。只重新计算 32 行 fixed-head/softmax；CE 计算 0，body/law/solver 0。

三种 majorant 对全部 256 对样本给 `D−U`，阈值固定 `1e-10`，另列 `2e-10` 诊断余量；逐候选以 32 例均值给相同判定。它们只能叫“精确实数前提下的 binary64 充分条件诊断”，不能声称严格 native 资格。没有满足条件也必须报告零。

同时逐例比较新的 cap 与旧 original/improved cap 的 infinity/L2/预算比率；不以均值替代全体分布。路径条件 forcing、带符号实际重构、residual-only majorant 三组结果分别命名，不以漂亮的后验结果冒充事前可保证的下降。

## 6. 固定数值检查与失败

所有输入有限、population 非负、escape=0、边界/速度在原 profile 域内。输出无 clipping 修复/再归一化。浮点代数检查固定为 `atol=1e-10, rtol=2e-12`；质量/初态/source 对照另保留逐位计数与实际最大误差。不因失败改变容差。

逐步核对：`gamma<=.25*A`；reset L1≤min(2,30|db|)；forcing 范数≤spatial bound≤mass bound；mass bound≤max-column*(A+age0)；`x≈x_v+x_reset`；重构误差、nu 与 original actual error；新三界的排序、对应旧界的排序和实际 feature error 包含关系。浮点不满足的项全部保留并标失败，不删除不利样本。

可将完整矩阵形式与独立 exact-rational 小范围核验对照，但本脚本自身只使用 binary64，不能借用未运行或不同范围的严格证明标签。

## 7. 成本、输出与一次性执行

本分析独立目录、create-only `execution-v1`；单 CPU、墙钟上限 120 s、地址空间 2 GiB。拟形成 reference B3 系数 10,240 组、candidate B3 系数 81,920 组；每个候选步对五个向量使用 T（总 x、两通道、actual e、reference p），另一次 reference T，合计 **419,840 个 48 维分析转移作用**。这是真实新增计算，会记账；不能笼统称作没有工作。新增 native body/law 调用、训练、target/regression、VJP/JVP、云请求全部为 0。

保存全部候选与逐例 JSONL、完整总 signed reconstruction、三种界、全部必要逐步范数/质量/残差诊断、最终通道向量、输入与输出清单和实际成本。每个候选完成即写单独 NPZ，后续失败不覆盖已完成前缀。禁止复制原 57 MB人口输入；没有 dense `[candidate,sample,time,cell,48,48]` 矩阵大文件。输出预计约 50 MB 未压缩，最大 128 MiB。分析主体有120秒wall alarm；报告总时间从导入依赖前开始，包含导入成本。脚本/协议/输入 pins 冻结后只执行一次，不按结果调常数、改选择或扩样本。
