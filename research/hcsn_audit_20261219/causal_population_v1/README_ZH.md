# 两 cell 因果概率流与连续边界原型

本目录把固定格点概率质量、不应期队列、Call/Risk 驱动和连续边界过滤器组合成可执行有限模型。源码、固定方向和门限先发布，再允许一次资格运行。b 是设计的因果过滤状态；本版没有把它称为已求解的时变最优 QVI 边界。

## 计算图

\[
m_n=Lx_n,\quad I_n=u_n+Wb_n+Zm_n,\quad \eta_n=\beta+Hm_n,
\]
\[
x_{i,n+1}=T_i(I_{i,n},w_i)x_{i,n},\qquad
b_{n+1}=(1-\alpha)b_n+\alpha B\tanh\eta_n.
\]

所有右侧只读旧状态。事件质量 e 是首格吸收流，时间戳为下一时刻；它进入队尾，经固定整数不应期释放，释放当步没有再次流动。上端为有限反射截断。

固定 C/P 是重构模型的设计特征，未证明为这个反馈过程的最优价值或真实首达风险。绝对坐标为 V=b+S，b 的变化移动绝对格点。本版 b0 梯度保持 margin 分布固定，不处理边界扫过固定绝对分布的额外吸收。

参考：[完整联合模型](../CAUSAL_POPULATION_BOUNDARY_COMPOSITION_ZH.md)、[根审阅](../CAUSAL_POPULATION_BOUNDARY_REVIEW_ZH.md)、[独立数学复核](../CAUSAL_FEEDBACK_MATH_REVIEW_ZH.md)。质量切空间上的多步收缩有充分条件；当前候选不宣称已通过该全域条件。

## 接口和范围

- forward(config,u,x0,b0,cell_order=None)：完整状态、事件、释放、逐步 cell trace、质量、绝对格点。
- reverse(trace,xbar_T,bbar_T,ebar,include_feedback=True)：channels/W/Z/H/beta/u/x0/b0 梯度及全部反向状态。
- jvp(trace,directions)：独立切线 stencil，返回 dx/db/de，不调用 reverse。
- L/B/alpha、格点、reset、扩散、特征尺度和队列长度固定，当前接口不返回它们的梯度。
- 两 cell 可有不同队列长度。固定资格为8格点、R=1/3、16步、20维概率状态与2维边界。
- 过滤器限于 |eta|≤1。超域抛 DomainError，没有 clipping 或替代零导数。
- 运行时错误携带 partial_trace，driver保存；轨迹建立前的形状拒绝可能没有部分轨迹。
- include_feedback=False 只删除 L.T@mbar 与 W.T@Ibar，保留本地反向、过滤器和直接参数外积；它仅用于反馈遗漏对照。

## 固定资格

目标为非质量终端平方损失加事件损失。八类预定方向是 channels/W/Z/H/beta/u/x0/b0；x0 在每个 cell 内零和且仅改变原正支撑。每类固定使用1e-5和5e-6中心差分，保存实际输入、标量分母及整段轨迹。

独立 JVP/VJP 检查内积恒等式。总质量目标另核对初态伴随1、其他梯度0；质量门本身不能检测所有反馈遗漏。错误反向必须在至少一个非质量方向上明显偏离FD；门限不按结果修改。

同步控制交换 cell 计算顺序。因果控制只修改第8步输入：过去状态不变，概率状态下一步响应，边界再延迟一步响应。

warm-state 在第7步分块，携带完整 x/b。前向拼接须与整段一致；反向先处理第二段，再将其初始 x/b 伴随传入第一段，参数梯度相加、输入梯度串接。局部时间戳按调用重新起点，物理时间由分块偏移恢复。

W=Z=H=0 时，轨迹和共享变量梯度与两份独立 core 比较，边界与显式几何级数比较。零矩阵基点的 W/Z/H 参数梯度仍可能非零，没有错误要求它们为0。

三项拒绝是过滤器超域、输入形状错误、重复 cell 顺序。预期顶层调用：forward41（38成功、3拒绝）、reverse6、JVP1、独立core forward2/reverse2。嵌套 one-step 调用另在 trace 记录，不与顶层时间重复相加。

## 依赖、原件和执行

population_flow.py 逐字绑定 SHA256
78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d。
该尾部修订的114项新点资格与原核185项轨迹资格各自保存；本原型没有重放旧面板。

SOURCE_FREEZE.json 绑定全部必需源码、协议和审阅；EXECUTION_FREEZE.json 单独绑定控制器及源清单。run_once.py 必须传入已发布的40位源码commit和64位执行清单SHA256；原输出目录仅允许首次创建，不重试覆盖。

控制器限1GiB地址空间、CPU60秒、wall120秒，六个线程环境变量请求为1。保存唯一子进程stdout/stderr、退出、资源和前后源码身份；未验证native线程数或CPU affinity。

driver保存输入、输出/部分轨迹、异常、逐调用及按kind成本。artifact_manifest_before_summary.json 绑定其之前全部原件；完整归档成员表覆盖该清单、summary和controller。初始化导入或最终身份检查失败由controller保留原退出和日志，科学summary可能不存在，不能报告为通过。

本版资格有限网络的完整梯度、因果通信和连续状态恢复。标签训练、泛化、同质量计时、原始多模态编码、HIA/GPU部署仍需独立任务证据。
