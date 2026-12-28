# 两个新 F、同一个真实 N2 图、十个同点 R

## 1. 本版本的实际计算对象

这是一个新的 **actual-hard-words-held-fixed-for-conditional-adjoint** 源码 profile。它让两行原已曝光开发输入分别经过新的固定塔 F，把两个真实 `(1,4,768)` embedding 注入同一个真实 GC N2 forward，然后从这一图取得 J 和四个 H 的完整条件 cotangent。它不更新权重，不把硬 codec 当可微，也不把原 GC、旧 embedding 或另一 profile 的 PASS 当作本次结果。

依赖保留原字：GH 源 `ac602bdf…`、其 GC V1R1 及 active/Joint/paired 全闭包；projection 算法以 Colab V2 `4e4fbdee…` 为逐字参照，当前 desktop 算法/环境参照为 V2 science `1fbd42ea…`（V1 准备失败，0 模型）。desktop 的 `ep_environment` 是新的真实环境边界，不能沿用 Colab 环境证明。完整实际 provider MF 与每个 F ticket 必须一致，并由 root 独立准入其完整 source/环境；准备代码版本可变时，所有七个算法模块、九个 helper、环境薄边界与 entry 仍须逐字匹配冻结参照，不能仅以名字继承权限；没有实际 F、当前 Python/NumPy、native compatibility 和 root origin admission 时拒绝执行。

两行必须同时替换：packet 02 为 `d5b3e58e…`，packet 03 为 `3236ca17…`。只替换一行不能称为新 F 的全 N2 梯度。两个 F 的共享 W 必须形状及完整原字相同；不通过名字相同或短摘要推断同一点。

## 2. 同点链与单位化伴随

对 row i、模态 m 的固定塔末层输入 h、固定 mask 和共享投影 W，令

\[
q_{im}=\frac{1}{n_{im}}\sum_t M_{imt}Wh_{imt},\qquad
e_{im}=q_{im}/\|q_{im}\|_2.
\]

实际 provider 要求 `n>0`、有限值、`norm>1e-12`。在同一实数表达式、mask/tower 固定、该非零范数域，任一全局列 c 的 embedding cotangent b 满足

\[
\bar q_{im}^{(c)}=\frac{(I-e_{im}e_{im}^{\mathsf T})b_{im}^{(c)}}{\|q_{im}\|_2},\qquad
\bar W^{(c)}=\sum_{i,m,t}\frac{M_{imt}}{n_{im}}\bar q_{im}^{(c)}h_{imt}^{\mathsf T}.
\]

NDU 的 context posterior 已进入每行 b，因此共享 W 的两个实际 R partial **相加，不额外除以 2**。每行各有 J、H_T、H_I、H_A、H_V 五个独立 R 输出；总计两次 F 与十次 R。可先执行两个 J replay，再执行八个 H replay；这只是阶段划分，不能覆盖同名输出、复用一次已消费的 Torch graph 或把一列当成五列。

原 F 的 raw/unit F32 词精确提升为 F64 是输入取值接口。GC 的 F64 cotangent 转为 R 的 F32 seed 是显式舍入。R 重新执行四个 Linear、四个 pool，逐字核 hidden 和五个 pooling 字段与 F 相同，之后执行一次真实共享 W autograd VJP。这是 fresh-point replay，不是跨进程反序列化原 live graph；没有假定全 IEEE 图可微或没有舍入误差。

`eg_replay_sum.aggregate_column` 完整读取两个实际 R journal、原 gradient return、F/seed/W 绑定后，执行 F32 partial → F64 提升和一次逐元素相加。它是新的保存值数值工作，作者未运行。它不执行 Torch，不增加 F，也不把两次 F32 VJP 与一次跨行 Torch VJP 宣称逐字相等。

## 3. 真正的 NDU forward 与原单次消费

`eg_public_checkpoint` 从同一原 58 数组 checkpoint 恢复原 base 23、kernel、shared 11；逐数组字节核原 metadata。它不要求另外两个旧 NPZ 容器，也不冒称它们已恢复。新 public loader 只读八个实际 observed bodies，完整绑定旧公开 selection/observed/embedding **元数据**；旧 embedding bodies 不读取。原 cohort 身份只保留目标来源关联，新 embedding 身份独立进入实际 root input/initial tapes。

每行真实 GC forward 消费新 embedding，经原 input 与 initial 两路进入 400-state；保留 common raw/output/cache、控制、budget、16-tick 分支和 active 原执行费。两行共 16 个真实 child、256 个 physical ticks。原 active gain 是完整候选之后的 flow 参数；本包不按 gain 缩减实际候选计算或收费。

18 个真实 bundle 的 72 个 payload 全部封存并完整读回，之后才允许原 GH 的三个已曝光 target/terminal/reader export body。两行每行 Stop 加八个 child 的四个真实 hard score、原 joint score 全返回保全。新的 72 门不冒充旧 192/128 门，也不构造假 Frame、旧 seal 或目标释放回执。

一个新原 `NativeClient` 完成 HELLO，原 `gc_objective.evaluate` 创建八个真实 LINEARIZE 上下文；同一图一次 `gc_reverse.consume` 完成八个原 VJP。J 的 native handle 不重置、不从旧日志伪造。四 H 使用同一真实图、同一 actual law 的原归一 CE 反向，未伪造额外 native handle。

## 4. J、四 H 与硬终端导数的边界

J 保持原 GC raw-log action/context CE、原 C0 负风险号和原费用位置。四 H 保持原 GC event/action/context 的 normalized gross-quality CE。它们不是数字终点消费者中新定义的 normalized J，也不是同一个 IEEE 标量的重命名。

对负指数收益 CE，固定支持的归一式为

\[
C=-\eta^{-1}\log\sum_a\pi_a e^{-\eta v_a},\quad
\pi=\operatorname{softmax}(\ell),\quad
\omega_a=\frac{\pi_a e^{-\eta v_a}}{\sum_b\pi_b e^{-\eta v_b}}.
\]

同点偏导是 `bar_v=omega`、`bar_ell=(pi-omega)/eta`。raw-log CE 的 log-word 偏导为 `-omega/eta`；总质量项不得遗漏。共享参数同时影响 value、actor logits、事件概率、increment span、state-dependent rho/kappa/A 时，原 GC reverse 逐路累加。冻结旧偏好头权重并不冻结各节点 rho/kappa/A；本包保留这些 state 链，不宣称外生任务偏好固定。

原 GH hard provider 给出实际 hard values，五个 terminal derivative 均为 None。因而本包计算的是：**本次输出的实际 hard words 已固定时，控制概率、state-dependent preference 和递归 C0/CE 图的条件导数**。它不是改变 generator 后重新 codec/argmax 的 hard-quality 导数，也不是一个随机 hard decoder 的 score-function 实现。某些 generator/gain/encoder 路径可能为零；不因零梯度改换 surrogate 或重选样本。

连续 generator 真梯度需要另一个明确的 terminal derivative 或采样 law 训练协议。此处不借四个 hard 值伪造四个质量梯度，不借共享参数表的 16,255 行冒称 foundation 全模型训练。当前只能把真实条件 embedding bar 接到固定 towers、单一共享 projection W；missing embedding、全部 tower/backbone、tokenization、hard codec 的参数梯度没有实现。

## 5. 原返回与新票据

`ObservedCapture` 只在原完整 `gc.<column>.root.<row>.complete_return` 已获得原 Store 的 ACK 后旁观保存。必须恰好十条，六字段 ACK、phase `center_reverse`、run identity、row/column、完整 value identity 与 consume 的同一返回逐项相等。新 ticket 由原 `ep_boundary.bind_common_cotangent` 生成，真实 root input identity 与新 F ticket 绑定；原 common embedding 必须等于五列总表中的对应行。

这一链保留 input 与 initial 两路 embedding bar 之和；raw/output carry 分开，已经进入 full state 的 psi 链不重复加诊断 coefficient bar。票据中不允许旧 embedding bar、伪 durable、缺失 cotangent 或把缺失项补零来冒充同点反向。

F、NDU、各 R 的 normal/完整归档和外部来源准入仍独立。算法内的 `passed` 不能替代父 normal、全日志、完整 archive 和独立 reader。root review 只绑定已经存在的输入，实际绑定 identity 排除 review 本身，避免 SHA 循环；未知证据保持 null 并拒绝。

## 6. 本阶段不产生的结论

无权重更新、无步长选择、无硬质量改善/泛化/全局最优结论；两输入早已曝光，不标作新 holdout。新 F/R 资源与编码成本另列，原规范费用不冒称硬件计费。新 native binary 明确新环境、新 pin，有限六命令资格只是兼容门，不把它与旧 executable 或全实数计算判作同字/等价。
