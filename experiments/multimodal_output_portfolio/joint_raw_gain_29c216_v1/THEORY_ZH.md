# MM4 同 parent 的四模态 raw-gain 原语与完整局部反传

本片是独立、尚未运行的向量资格。它落实连续 portfolio 稿中的解析 raw-flow 路线 A：四个原 MM4 candidate 从同一个完整 parent physical400 及其派生 readout/head cache 产生，随后连续控制各模态 raw 的采用程度。它不是独立 Brownian clocks，不把 gain 当作计算时间比例，不改变既有 H2、paired 或 portable 的目标和结果。

## 1. 状态、生成器与真实工作

parent 包含实际 physical400、同字绑定的 composed/readout tape、四个完整 precodec raw 数组、四个当前输出数组和原观察身份。text raw 形状为 (64,257)，I/A/V 为 3072/16000/12288。原观察仅决定原来的四个 text 槽、768 image、8000 audio、6144 video 坐标。

每次 forward 真正调用原 `h2_raw.candidate` 四次。每个 candidate 使用同一 parent cache，原 `modal_actuators.forward` 的完整算术、临时初始输出、numeric stencil、text tape、所有中间数组均留存。父级 raw 不由这些临时初始输出替代。四个结果产生后，采用程度才由 gain 决定；gain 为零也不跳过候选或其旧 tanh。八个 generator 参数块为 T/I/A/V 各自 weight 和 bias，共 16120 个 F64 词。drive20 和 critic115 不在本原语的活动参数中。

令原完整 raw 为 R，四候选在各自固定支持上的 raw 为 U_m，gain k_m∈[0,1]，duration t∈[1/2,2]。定义

\[
d_m=e^{-k_mt},\qquad \alpha_m=1-d_m,
\qquad R'_m=R_m+\alpha_m(U_m-R_m).
\]

这是在 candidate、physical 和 cache 保持固定时解析解出的 flow。代码用 `-expm1(-k_m*t)` 得到 alpha，并保存 exp 与 expm1 的原 F64 返回。未选中的 raw/output 词原样 carry。选中 text 输出为 R'；numeric 输出为 tanh(R')。physical400 本步恒等 carry。duration 只是该解析 flow 的参数，本片没有把它解释为真实 CPU 秒或 QVI 的 dt。

输入 physical 与 cache 不能独立任意变动。`gain_parent.validate` 核当前400词与 cache 内 readout state 的全部词相同；physical 方向端点必须重新调用一次原 composed.forward。原始 parent 由固定实际 warmup 获得，禁止用新构造的 synthetic feature 替代当前 readout。

## 2. 完整局部 VJP

令 z_m 是本步新输出的 cotangent，v_m 是未来 carry 返回的、已经位于 raw 层的 cotangent。两者分开输入。numeric 先做一次

\[
b_m=v_m+z_m\operatorname{sech}^2(R'_m),
\]

text 为 b_m=v_m+z_m。不能把 v_m 再乘 tanh 导数。对选中支持：

\[
\bar U_m=\alpha_m b_m,\quad
\bar R_m=(1-\alpha_m)b_m,\quad
\bar k_m=t d_m\langle U_m-R_m,b_m\rangle,\quad
\bar t=\sum_m k_md_m\langle U_m-R_m,b_m\rangle.
\]

未选中 raw 的 b 直接 carry。这里把 parent output 视为其 raw 经原输出映射得到的冗余缓存；并非另一个独立可训练输入。实际资格的 raw 端点同步更新所扰动 numeric 输出，physical 端点则保持 persistent raw 固定。

四份 \bar U 各自交给原 `h2_raw.candidate_raw_pullback`。这一路不再调用旧 overwrite 反传，也不对 candidate raw seed 再乘候选 tanh。它返回每个实际消费的 generator 块、固定 base head 路与新 affine residual 路共同产生的 feature bar，以及已保存可见 stencil 的诊断 bar。四个 feature bar 相加后，只调用一次 `learned_mass_readout.pullback`。其 full-state bar 与 physical 恒等 carry bar 相加；boundary 的原 2/SPAN 导数已经在旧 readout 中，不另加一遍。

这证明 real-expression 局部 Jacobian 的链式关系。它不微分 IEEE 舍入、源准入谓词、支持集、argmax、floor/round、硬 codec 或质量评分。duration 的解析 bar 保留，但本固定四方向资格没有给 duration 增添数值差分案例。

## 3. 条件梯度与后续训练的界线

本资格把两行实际 warmup 后的 parent 视为冻结边界输入。generator 方向只改变新步候选生成器；不会重新生成 warmup，也不把 warmup 的历史参数依赖漏掉后仍称端到端训练。若将本原语放入长路径训练，同一 theta 在不同步使用时，每步直接参数 bar 都须累加，parent_raw 和 parent_physical 必须按反序继续送回真实上一层。若继续到 encoder，需要原 input/initial tapes 和实际 encoder VJP；当前只有已固定的 F32 embedding，未实现 foundation encoder 训练。

旧23块、kernel、beta、支持规则与三控制块保持原词。本片不求 C0/CE、不训练偏好、不评分，所以不能据此推出 NDU 或 hard utility 上升。以后可将真实递归 NDU 的输出 bar 接到本 VJP，但必须采用同一费用位置与已证明的共同单调域，并以新的完整 hard 输出作候选接受比较。已有 portable 的 NDU 上升而自身 hard CE 下降是保留的实际观察，不能通过本片的新 probe 改写。

## 4. 固定目标无关 probe

每行 scalar 为

\[
F=\tfrac12+\sum_{m=0}^3\frac{1}{16|S_m|}\sum_{j\in S_m}o_{mj}
+\sum_m\frac{1}{2048D_m}\sum_jR'_{mj}
+\frac1{256\cdot8}\sum_jx_j^{boundary}.
\]

text 的 o 在这里取 tanh(text logit)，numeric o 为本步已有输出。N2 probe 是两行平均，center 反向每行 seed=1/2。因此参数、gain、boundary 和 raw 四类方向都经过实际被比较的链。这个人为 probe 只服务导数接线资格，不是任务效用、训练目标或替代 hard NDU。

方向来自固定索引奇偶的 ±2^-6。仅当原准入盒不能容纳固定 ±2^-15 端点时，相应方向坐标按源中的事前规则置零；不是依据输出质量或差分误差选方向。generator 端点复用旧全11块 proposal/box规则，但后三块方向为零，并要求实际 clipped_words 全零。所有原 proposal 返回、方向及 edge mask 均保存。

固定 tolerance 为 2^-18 + 2^-8 max(|FD|,|VJP·d|)。四个经验方向通过只说明这四个保存 F64 端点的有限差分一致；signal 很小时绝不声称相对精度或统一导数误差，更不证明神经网络全局最优。

## 5. 费用与零 gain

一次原语先从实际整数 work-vector 预扣四个候选的全部工作，再执行；失败不退款后继续。gain 不缩减 candidate cost。零 gain 案例仍实际调用四个 candidate、exp/expm1 和 flow 算术，最后保留原 raw/output 词。它是昂贵的零采用度对照，不是 free Stop。

此原语尚无新的现金 tariff，不改变原 PRICE 或旧 static/dynamic fee。若作为实际控制模型使用，必须明确四候选计算是否为已经付费的 preparation，或每步实际重新收费；禁止只按 k_m 收费却完整计算四个候选。warmup 的两次原 N2 初始化、八次 root candidate、两次 text child candidate、32 ticks、两次 critic/policy、八个 kernel return 全部另账。

## 6. 原件和无损 stencil 外引用

原 typed Encoder/GraphView 与27类 registry 原字继承。新表示仅把完整 visible-stencil 子图外置为：原 packet 身份、mode、完整原 typed graph 与全部数组字。每次逻辑出现有独立 instance ID；同一图中重复同一实例仍共享，两个不同实例即使内容同字也不合并身份。每个后生 stencil 必须先与完整旧子图逐类型/字段/数组/alias 比较。

若有跨 stencil 边界的后代共享，源明确拒绝而不悄然复制后假称 alias 保留。原 audio 的可共享常量 tuple (3999,12000) 是真实风险，因此不把两个 audio candidate 或全部80返回拼成一个最终大图。每个实际返回独立封存，最终结果仅引用其完整 manifest。单一 common-root 图有各 mode 一个 stencil，允许其同对象重复引用。

CAS 只复用全字相同的 blob。相同完整 candidate identity 的后生实际返回先逐项比对，才可引用已经保全的完整 graph；四候选函数仍每次真正执行。缓存不是科学计算的跳过。所有实际完整返回写入/fsync/全读回后，才给 durable ACK。比较失败先保存完整失败对象及原始错误，不进入下一候选。

## 7. 明确范围

两输入是已暴露 development，非 holdout；P17/P37 与七视频目标不接触。全 annotation 历史访问、encoder 预训练历史未知不被消除。本包来源已固定，但 root 的新实际 normal、host、磁盘、完整保全及 independent readback 仍必须分别成功。源码、AST 与本推导均不是新候选的 actual PASS。
