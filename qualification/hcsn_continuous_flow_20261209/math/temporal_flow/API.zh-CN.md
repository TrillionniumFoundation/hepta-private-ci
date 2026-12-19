# 导入、接口与证据范围

## 目录和依赖

将本目录放在 qualification/hcsn_continuous_flow_20261209/math 下，工作目录设为 math。上一级必须有仓库内的 reflected_channel_parameter_jvp_v2.py，散列为 af453af26274671eef0c24e09aeba5f4ecebdf1331d8cb6c739956ccba1ab83a。此依赖只供旧解析表核对及协议校验，运行主模型无需旧表。请保留所有固定清单和原始结果文件，后面的研究会核验前面结果的原始字节。

记录环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、mpmath 1.3.0。mpmath 只用于区间检验和完整重放的版本记录。NumPy 需包含 trapezoid。未用 PyTorch、CUDA、外部服务或下载数据。requirements.txt 锁定重放所用的三项外部依赖。运行前 10 轮的隔离重放命令如下。

~~~bash
python -E -s -B -m temporal_flow.replay --verify-only
python -E -s -B -m temporal_flow.replay --record my_replay.json
~~~

第二条命令将依赖项复制到本目录下的新临时数学根目录，每个测试启动独立 Python 进程。新建输出要求文件名未被使用。输出中的 all_reproduced 检查所有原始结果的可重现性。只排除 wall、seconds、total_seconds、fit_with_diagnostics_seconds 四类耗时字段，另行检查退出码和原始通过标记。一个正向复现包含第 9 轮的原始失败和第 3 轮训练起点不一致的原始测量。第 10 和第 4 轮分别是两者的修正。其他平台若有数值末位差异，精确重放会失败，原协议的算术误差阈值仍可另行核查。freeze.py 是初次封存工具，重放不调用它。

## 算子与信号

~~~mermaid
flowchart TD
    P["六个物理参数与墙"] --> A["移动有限体积与等待槽"]
    P --> H["热核与首达积分方程"]
    A --> D["离散匹配成本和冻结读出"]
    H --> C["截断高斯积分"]
    H --> M["解析矩与释放折角积分"]
    D --> B["双总体有时延反馈"]
    B --> S["静默稳定性检验"]
    D --> Q["移动路径的离线条件定价"]
    M --> F["历史控制器与伴随"]
~~~

实时反馈路径只读当期和过去信号。Q 使用给定的后续路径，用于离线收支与目标计算，不属于网络前向输入。C 与 M 在同一事件网格比较的是两套读出算法。历史积分法与有限体积法的发放率离散彼此独立。

## 可调用的接口

|入口|输入约定|返回结果与限制|
|---|---|---|
|flow.Mesh(n,m,dt)|活跃单元数、剩余等待槽数、单步时长|要求复位点距两墙超过一格，不应期步数在 $(1.5,m-.5)$，其余条件见 check|
|flow.equilibrium(mesh,p,q)|12 维参数及初始墙坐标|固定墙、单位质量的 $n+m+2$ 维状态。将此向量交给 rollout 后按独立输入处理|
|discrete.rollout(mesh,p,s,x,prescribed=False)|初态与一维命令序列|states、values、jvp 和 vjp。外部指定模式每条命令直接给出下一墙坐标|
|flow.rollout|同上|仅更换为原连续极限表的等效等待读出|
|discrete.tables(mesh,p,b)|物理下壁 $b$|活跃与等待各行的 $U,C,h,N$，局部偏导、匹配成本及其导数|
|discrete.conditional 与 discrete.totals|mesh,p,已执行的 path|给定移动路径的离线未来价值矩阵，或累计收支与梯度|
|network.decode(raw,channels=True,cut=False)|39 个原始数值|两组参数和传输时延。channels=False 同时移除控制器、通信和终端的 C,N。cut=True 移除接收端传入边|
|bounded.forward(config,x)|一维发送端驱动|两个总体、四维有时延信号的反馈轨迹。score 为接收端终端标量。vjp 返回 39 维梯度、输入梯度和初态梯度|
|continuum.terminal(p,steps)|六物理参数加给定墙偏置与正弦振幅|首达积分与截断高斯方法的六个终端量，另有质量偏差与最小发放率|
|knot_v2.simulate(p,w,q0,x,prescribed=False)|12 维参数、固定三组初始等待质量、初始墙坐标和一维命令|当前 y 各行为 $J,W,C,N$，q 是全部墙坐标，支持 jvp 和 vjp。时域固定为 .8，初始剩余时间固定 .05、.10、.15，要求 $d>.15$ 且大于步长|

12 维参数顺序由 flow.PARAMS 给出。前六为 $D,r,c,L,a,d$，后六为 $\tau,\beta,w_b,w_C,w_N,w_F$。网格状态依次为 $n$ 个活跃质量、$m$ 个按剩余时间从短到长排序的等待质量、墙控制坐标、前段发放率。完整读出顺序由 flow.OUTPUT 给出。速率和坐标均不计入质量。离散和历史两条控制路径的时间更新可以不同，作算法比较时用相同的外部墙路径。

~~~python
import numpy as np
from temporal_flow import flow, discrete, network, bounded, history, knot_v2

p = flow.DEFAULT.copy()
g = flow.Mesh()
s = flow.equilibrium(g, p, -.18)
x = .35 * np.sin(.2 * np.arange(40))
path = discrete.rollout(g, p, s, x)
bars = np.zeros_like(path.values)
bars[-1, 5] = 1
gs, gp, gx = path.vjp(np.zeros_like(path.states), bars)

model = network.decode(np.zeros(39))
trace = bounded.forward(model, x)
d_raw, d_input, d_start = trace.vjp()

p[5] = .16
series = knot_v2.simulate(p, history.DEFAULT_MASS, -.18, x)
dy = np.zeros_like(series.y)
dy[-1, 3] = 1
dp, dw, dq0, dx = series.vjp(dy, np.zeros_like(series.q))
~~~

## 结论应匹配的对象

|对象|可推导的结果|仅作了数值检验或仍开放的内容|
|---|---|---|
|有限体积离散|正性、质量守恒、固定墙稳态增益网格恒等式、各局部算子的导数、固定代价附加项的计数恒等式|多步差分和伴随一致性。未证明任意网格和反馈的收敛率|
|给定光滑墙的连续方程|反射首达核、确定时延、Volterra 解的唯一性及有限维光滑参数导数、冻结双矩公式|跨离散的数值收敛只覆盖一个运动墙族和指定初态|
|双总体有界反馈离散|保护坐标的解析界。两份冻结解码后实数参数的静默稳态唯一性与局部指数稳定性依赖区间包围|浮点谱值、静默实测、训练与线性对照。未证明全局吸引|
|历史行离散|把显式折角单独积分时有连续时延一阶导数|复步长局部偏导、完整时序伴随和全坐标差分。未证明任意时长上浮点稳定|
|训练代价|解析局部导数和时序伴随使 BP 可用|没有由此导出无 BP 的端到端全参数解，也没有大模型吞吐证据|


## 固定工作点的加速与校验

held.Held(p,w,q,n,derivative=True) 在固定墙坐标 q 上求 $n$ 步首达、等待、优势和事件数。基础坐标必须是常数。输出属性 y 的时间轴含起点。jvp(dp,dw,dq) 接收六物理参数方向、三组初始质量方向和 $n+1$ 个**独立逐时**墙坐标方向。vjp(bar) 按上述三组返回余切量。shared.Shared 提供使用同一组预计算系数、二次时间和线性内存的直接基线。integer_residual.check(model) 另行给出已生成发放率离散方程的求解误差上界。

~~~python
import numpy as np
from temporal_flow import flow, history, held, integer_residual

p = flow.DEFAULT.copy()
p[5] = .16
n = 160
fixed = held.Held(p, history.DEFAULT_MASS, -.18, n, derivative=True)
time_direction = np.sin(np.arange(n + 1) * .12)
variation = fixed.jvp(np.zeros(6), np.zeros(3), time_direction)
bar = np.zeros_like(fixed.y)
bar[-1, 3] = 1.
grad_physical, grad_cohort, grad_wall = fixed.vjp(bar)
rate_bound = integer_residual.check(fixed)['solution_bound']
~~~

固定墙版本不接收未来命令。其时序卷积在实数算术下是下三角因果的，浮点 FFT 可产生约机器精度的前缀差或极小负数。它不替换任意动态工作点的反馈训练。第 11、12 轮在前十轮隔离重放之后单独封存，另用以下命令复现。

~~~bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m temporal_flow.fft_qualify replay11.json
python -B -m temporal_flow.shared_qualify replay12.json
~~~


## 时变闭环的线性存储方案

stream.simulate 与 knot_v2.simulate 共用调用方式。它在任意给定墙或内生反馈上按时间差预计算纯时间核。保存全部事件和墙历史，按需重新生成每一行的局部导数。生成的轨迹对象在 derivative=True 时提供 jvp 和 vjp。每次切向、伴随都重新评估局部偏导，避免保存二次规模的导数矩阵。时间仍为二次量级。第 13 轮重放和整个目录的散列核对如下。

~~~bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m temporal_flow.stream_qualify replay13.json
python -B -m temporal_flow.verify_artifacts
~~~

除了固定的连续时间方程，第 14 节给出 $q'=(2\tanh(R/2)-q)/\tau$ 反馈下有限时域连续解及一阶变分的论证。其中使用有界速度、连续输入、固定初始等待原子、正复位间隙。固定严格正传输时延时可按时间区段延拓。第 14 节的结论独立于有限体积与积分求积器，尚未由独立审阅者复核。


## 建议的时变反馈接口

analytic.simulate 与 stream.simulate 的参数及结果相同。通常要一次前向再一次反向时，推荐 analytic.simulate。它复用纯时间与当前点的一维导数缓存，历史上真正依赖两端位置的项按解析公式重建。仅追求最低留存内存时可使用 stream.simulate。最慢的 knot_v2.simulate 保留为独立算法核对。重复对同一轨迹做大量方向变分时，缓存全部导数的代价应重新权衡。

~~~python
import numpy as np
from temporal_flow import flow, history, analytic

p = flow.DEFAULT.copy()
p[5] = .16
drive = .4 * np.sin(.12 * np.arange(80))
a = analytic.simulate(p, history.DEFAULT_MASS, -.18, drive)
seed = np.zeros_like(a.y)
seed[-1, 2] = 1.
gp, gw, gq, gx = a.vjp(seed, np.zeros_like(a.q))
~~~

完整的第 14 轮复现命令为

~~~bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m temporal_flow.analytic_qualify replay14.json
~~~

