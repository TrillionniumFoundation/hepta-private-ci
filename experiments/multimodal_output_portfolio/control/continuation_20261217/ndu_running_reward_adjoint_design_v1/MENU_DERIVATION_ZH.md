# 固定菜单的解析期望与检查方法

这是设计期的手工解析推导，不是执行输出。FIXED_MENU.json 的 rational strings 表示精确有理数；非有限输入使用显式 token，未来测试须构造真正的 NaN/+Infinity 后送给 API，而不是把 token 字典当作合法 rate。

## 单节点 mean 案例和边界

children=(1/4,3/4)，raw weights=(1,3)，所以 μ=5/8，p=(1/4,3/4)。profile 的 α=β=η=0，h=1/4，故
\[
U=5/8+r/4,\quad
g^t=(1/4,3/4),\quad
g^w=(-3/32,1/32),\quad g^r=1/4.
\]
r=0、1/2、−1/2 分别给5/8、3/4、1/2。r=−5/2、3/2 给边界0、1；只解释可行单侧方向，不作出域 FD。

上边界是有意义的实现检查：若错误地把 hr 加到每个 child 后调用旧 [0,1] checker，较高 child 会变为3/4+3/8=9/8而被拒绝；真实节点值却合法等于1。应直接对 RHS 加奖励并核 F(1)。

拒绝例 r=−3、2 的真实 RHS 分别−1/8、9/8，精确越界。NaN、+Infinity 和 rate 行数错是另外三项准入拒绝，共5项。

## 精确 cubic 根案例

α=1/4、β=1/8、η=1/64、h=1/2，children=(1/4,3/4)、weights=(1,1)，rate=49/512。

\[
a=17/16,\ b=1/128,\quad
\mu=1/2,\ Var=1/16,\quad
C=31/64,\quad hr=49/1024.
\]
所以 RHS=545/1024，而 \(F(1/2)=545/1024\)，唯一真实 U=1/2。
\[
D=17/16+3/(512)=547/512.
\]
由局部公式，terminal gradient=(288/547,224/547)，raw-weight gradient=(−64/547,64/547)，rate gradient=256/547。实现应核新 U 处的 D；沿用 zero-rate D 会改变这些梯度。

## 共享参数、重复 child 与不可达 reward

终端 a=1/4、b=3/4、d=1/2。节点 child 以(1,1)混合 a,b，h=1/2、r=1/4；节点 root 以(1,1,4)混合(child,child,d)，h=1/4、r=−1/8。所有 α/β/η=0。另有不可达 unused 节点，只有 child d、weight=1、h=1/4、r=1/3。

\[
U_{\rm child}=5/8,\quad
\mu_{\rm root}=13/24,\quad
U_{\rm root}=13/24-1/32=49/96.
\]
重复 child 的两个父边各给1/6 adjoint，累加后 λchild=1/3。按 branches=(child,root,unused)：
\[
g^t=(1/6,1/6,2/3),
\]
\[
g^w=(-1/24,1/24,1/72,1/72,-1/144,0),
\quad
g^r=(1/6,1/4,0).
\]

单个共享 θ 在0附近同时改变：
\[
a(\theta)=1/4+\theta/32,\quad
w_{{\rm root},1}=w_{{\rm root},2}=1+\theta/8,
\]
\[
r_{\rm child}=1/4+\theta/16,\quad
r_{\rm root}=-1/8+\theta/16,\quad
r_{\rm unused}=1/3+\theta/7.
\]
其余输出固定。完整三输入链给
\[
J'(0)=1/192+1/288+1/96+1/64=5/144.
\]
unused 的非零 Jacobian 必须乘0 adjoint，不产生参数梯度。

可独立把前向写为
\[
J(\theta)=
\frac{(2+\theta/4)(5/8+3\theta/64)+2}{6+\theta/4}
-\frac1{32}+\frac{\theta}{64}. \tag{A}
\]
(A) 的直接商法则同样给5/144。未来只用 θ=±1/65536 的两个预定 probe 作中心差分；不搜索步长、不优化 θ。两点域内性由这些有理表达式直接核，若实现拒绝应保留失败。

## 零 duration 案例

h=0、α=1/4、β=1/8、η=1/64，children=(1/4,3/4)、weights=(1,1)、r=7。ρ=0、a=1、b=0，所以 U=31/64；terminal gradient=(9/16,7/16)、weight gradient=(−1/8,1/8)、rate gradient=0。

这只检查已有 profile API 的 rate 链边界。异质 child 的静态 CE 不代表 h=0 的真实扩散 transition，因此该例不是连续时间 stochastic-kernel 一致性证据。

## 数值接纳与预算

13个主案例和2个参数 probe，共15个图请求；一次合法 evaluate 同时返回 value/gradients，不能重复调用当作额外未记账菜单。解析值/导数容差固定2e−12，单参数中心差分绝对容差固定2e−8；它们是 binary64 功能诊断门，不是实数证明误差界。

预定整体工作资源为10 CPU秒/20 wall秒、128MiB、1MiB单件/2MiB总量，零训练/随机/新模型/Torch调用。当前没有实现源码、运行输入或可启动 PROCESS；若 ROOT 接受设计，必须另建实际执行合同并保留原菜单。不能把计划状态当作已经 dispatch 或通过记录；ROOT 应先完成可审的实际源码/合同再执行。
