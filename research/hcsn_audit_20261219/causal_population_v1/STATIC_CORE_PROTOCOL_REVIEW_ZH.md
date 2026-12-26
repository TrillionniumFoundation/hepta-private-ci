# 因果两 cell 概率流：核心、协议与控制器独立静态审核

## 结论

本次只读静态审核通过，未发现阻断原定唯一资格执行的数学或字段契约问题。审阅包括完整同步 forward、离散 reverse、独立 rate-stencil JVP，以及最终 driver 的有限差分、错误反馈负控、因果性、分段持续状态、退化一致性与失败记录。只有 AST/内存 compile；0 被测模块 import，0 forward/reverse/JVP 调用，0 solver，0 科学执行。

| 文件 | 字节数 | SHA256 |
|---|---:|---|
| coupled_flow.py | 20306 | 52ea11cd364968689baf14d2727af9c2ad2810941073349ac8b5fc0f7f7d3c64 |
| population_flow.py | 10630 | 78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d |
| qualify_causal_population.py | 23287 | 27ed42f470e9098a2bb7d9c59b2829dab629b24345ce72bdbde5f8846e6c4002 |
| protocol.json | 5337 | eb952416600aaeba3cd4c490e7903ee91238ef15b952e3d0d25cb1a3834badad |
| run_once.py | 4959 | 5bdc8dd5bbd71eac178ebb36fc79d1c093babd88ee148fdb1dd7d45795e37175 |
| qualification_io_frozen.py | 25708 | 4c71aec1b5a1022886e2f27ea6b90e59439756d8a339e0c8855cc5adb6e63bf4 |

数学参照为 f0477d52197e06716e94d56d3c6712719add106c，接口草案为 9812768b7780d97c3a9075839b7c0b04bc2c25c6；独立数学复核为 d6d8e1e9b65ab8ce36594ba6929fe06b09531698。接口第一版固定 L/B/α，不声称对这些量提供训练梯度。

## 1. Forward 与固定模型身份

核心懒加载同目录 population_flow.py 并核对完整 SHA256，使用已经独立资格的 tail-v2 核，不重写其 rates、queue 或反向实现。两 cell 必须共用同一 binary64 Δt，但可以有不同 queue 长度。

每一步先从旧 x_n、b_n 一次计算 m_n=Lx_n、I_n=u_n+Wb_n+Zm_n 和 η_n=β+Hm_n；两个 cell 的局部调用都读取这份旧状态。局部输出先写临时 next_x，全部成功后才发布新 x/b。按 [0,1] 或 [1,0] 执行不会把新 cell 状态反馈到另一 cell 同一步输入。

边界更新使用旧 m：
\[
b_{n+1}=(1-\alpha)b_n+\alpha B\tanh(\eta_n).
\]
因此 u_n 当步影响 x_{n+1}/e_n，但首次影响边界是 b_{n+2}。driver 对未来输入 k=8 的不变前缀及两个非零响应使用了正确索引。

过滤器明确只接受 |η|≤filter_eta_limit≤1，稳定计算 sech²，避免先在饱和尾部下溢再乘大型反馈矩阵的额外承诺。这个限制是真实 API 域，不是科学执行后根据结果裁剪。

相对格点固定，absolute_grids=b+s；b0 导数保持 margin 初态固定。b 是人为设计的 filter，不是已求解的时变最优 QVI 边界。当前绝对坐标运动包含 db，不添加扫过固定绝对 V 分布的吸收。

## 2. Reverse 与事件吸收回传

局部原核 reverse 合并下一步 queue 最后槽与当前事件损失伴随。全网 reverse 随后计算
\[
\bar\eta=\operatorname{sech}^2(\eta)\odot
\alpha B^{\mathsf T}\bar b^+,
\quad
\bar m=Z^{\mathsf T}\bar I+H^{\mathsf T}\bar\eta,
\]
\[
\bar x=\widetilde{\bar x}+L^{\mathsf T}\bar m,
\quad
\bar b=(1-\alpha)\bar b^++W^{\mathsf T}\bar I.
\]
代码读取下一时刻伴随后再写前一行，未覆盖尚需使用的量。通道、W/Z/H/β 和 u 梯度的时间累加/外积正确，初始 x/b 梯度由对应伴随第 0 行返回。

错误反馈负控只删除两条当前状态反馈项 Lᵀm_bar 和 WᵀI_bar，保留局部 cell/filter reverse 及直接参数外积。它准确对应协议声明，未将所有参数梯度人为置零。

总质量终端目标的控制合理：初态概率协向量为 1，其余当前可训练参数、输入和 b0 梯度为 0。该检查不能单独证明非质量反馈路径正确，driver 另有预定非质量目标、FD 与负控。

## 3. 独立 JVP

JVP 没有调用 reverse 或 core.forward；它从保存的局部 rates、输入导数与通道权重导数构造前向切线：
\[
\delta I=\delta u+W\delta b+ZL\delta x+
(\delta W)b+(\delta Z)m,
\]
\[
\delta\eta=HL\delta x+(\delta H)m+\delta\beta.
\]
局部 active 切线包含 Aδp、reset δq0，以及 downward rate 改变产生的流量差；首格吸收切线
\[
\delta e=\Delta t(d_1\delta p_1+\delta d_1p_1)
\]
同时进入事件输出和下一步 queue 最后槽。queue 左移与 R=1 空前缀情况均正确。

ddown 使用 tail-v2 已保存的 scaled weight/input derivatives，未重新计算可能丢失精度的 sigmoid*(1−sigmoid)，也未把已下溢的输入 slope 再乘大 feature。JVP/VJP 内积配对包括终端 x/b 和整段事件源。

## 4. 最终资格协议

预注册 16 步、两个 cell、8 个方向块：channels/W/Z/H/β/u/x0/b0；每块两步长 1e−5、5e−6。每次扰动重新计算完整因果轨迹，不冻结生成的 I/m/b。输入在函数调用前保存。

x0 方向仅使用原正质量支撑，并在每个 cell 内严格零和；两侧中心扰动保持非负。矢量参数使用实际保存的标量路径步长分母，各分量的 binary64 加法舍入仍保留。该面板是八个预定方向检查，不等价于穷举全部 Jacobian 条目。

非质量目标为终端二次量加事件损失。完整 FD 容差、负控差异至少 1e−7 的要求均预先固定。若错误反馈控制没有显出预定差异，应真实失败，不能事后改方向或阈值。

W=Z=H=0 的退化比较只核对原 core 共享变量与 filter 轨迹/初始边界梯度；未错误要求 W/Z/H 的参数导数为零。零参数不意味着该参数方向的导数为零。

## 5. 分段持续状态与反向衔接

在 split=7 分段时，第二段携带第一段完整的 x/b 末态。状态拼接去掉第一段重复边界行，每步 m/I/η/e/releases 直接串接，与全段比较。

反向先算第二段，将其初始 x/b 伴随作为第一段终端种子；第一段仍包含其自己的事件源。静态参数梯度求和，u 梯度串接，x0/b0 使用第一段结果。这正是共享参数和跨段状态的链式法则，不会把第二段的初始状态当作与前段参数无关。

每次 forward 的时间原点均为 0，协议已明确分段本地时钟语义。若展示全局事件时间，第二段需加 split*Δt；不能把第二段本地时间当作原流的全局时间。当前 gate 核对的是持续状态与梯度，不声称已经实施训练 checkpoint 系统。

## 6. 预期计数、记录与成本边界

静态计数为 network_forward 41（38 成功路径、3 预定拒绝）、network_reverse 6、network_jvp 1、独立 core_forward 2、core_reverse 2。三个拒绝分别针对 filter 域、输入 shape、重复 cell order。尚无实际结果。

driver 已增加逐调用及按 kind 计时，并写 artifact prefix manifest、由 summary 绑定其 SHA256。按 kind 的时间分解属于 scientific_calls 总计的细分，不能再加到总耗时；原核内部工作已包含在外层网络调用内。记录 helper 的历史科学函数仅被定义，没有被当前 driver 调用。

运行中的异常保存原 traceback，携带 partial_trace 时保存已完成步骤和 pending 状态，不跳过失败 cell。初始化或最终 source verify 失败发生在 panel 捕获层外，可能没有 summary；控制器仍保存 exit/stdout/stderr、源前后身份及 summary 是否存在。这是已明确接受的记录边界，不能将“无 summary”误报为成功。

控制器请求 1 线程、1 GiB、60 CPU 秒、120 wall 秒上限；这不是实际耗时，也没有验证 native 线程数或 CPU affinity。输出路径创建式排除覆盖和自动重试。

## 7. 不能从静态通过推出的结论

静态通过只允许按冻结协议进行唯一原始资格；它不是运行成功。该候选不验证 K 步统一收缩条件，不承诺全域长时稳定、连续极限梯度、个体随机 spike 的联合相关性、最优移动边界、真实任务泛化或训练速度优势。

本实现给出有限格点、固定 queue/reset、固定 features 的完整因果 BP/离散 adjoint。解析局部 rates 使精确链式可写出，但没有把端到端反传替换为闭式权重编辑。

