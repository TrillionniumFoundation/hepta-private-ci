# 共享参数场近恒等求解器：实际数值资格

本目录的 shared_control_contraction.py 将已证明的近恒等共享矩阵控制构造实现为 binary64 参考求解器；复用未改动的 shared_moment_reachability.py（Git blob a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3）。

模型为 F'=A(t)F、F(0)=I、F(T)X=Y，最小化积分能量 1/2∫||A||F²。对真实对齐、同坐标数据的精确聚合矩 S=XXᵀ、B=YXᵀ、e=||Y||F²，先通过共享可达性门；再用有理数精确检查 ||BS†−SS†||F²≤49/102400。这个有限区域内，理论给出唯一全局最小能量场。

求解从 Γ=0 开始，迭代 Γ←Γ+V−exp(ΓUᵀ−UΓᵀ)exp(UΓᵀ)U，保留至多 min(d,2r) 维计算空间；没有数值秩截断。实现分别计算两个 expm1，再求其和及乘积，避免接近恒等矩阵直接相减。16次 Taylor 的浮点乘加和基底转换目前没有完整区间误差包络，因此报告将理论全局最优结论与测得残差分开。

## 已实际执行

根代理最终冻结源 6becdaca42cf7ca0767ee87e24d153bf72f652cd 在原精确矩源 a4459b4 上通过 12/12 项检查，0 failures/errors/skips；执行前后源摘要相同。覆盖26个解析特例、5个独立生成的小根、1次独立 DOP853 全流比较（47次 RHS），以及4分片全部24个合并顺序。测得最大 Γ 误差4.21e-16、完整流误差7.01e-16、ODE比较误差3.52e-16、相对能量误差1.89e-15；最多9次迭代。以上是有限样本的实际 binary64 观测，不是所有输入的严格误差界。

另一审阅代理独立编写的8项 oracle 首次执行8/8，通过已知非对易初值的耦合 A/F/能量 ODE、守恒量、水平条件、基内部旋转、相同S/B但不同e反例、解析rank-one/SPD及边界分类。独立结果和源冻结单独保留，不合并成“20次独立实验”。

## 保留失败与修复

最初原型默认相对残差门2e-12，12项检查中11项通过；rank-one解析能量比较误差6.15e-18，大于原测试容许6.67e-19。没有放宽测试：将求解器默认残差收紧到2e-15后，全部原测试通过。另修复精确局部门通过、但浮点frame越界时的异常分类，报告NumericalRangeError而非数学不可达。

原工作副本的精确矩源曾多一个末尾LF，身份为8ed6b5ba6905afa6c37ac8d932bc412dfa340165；初次及第二次记录如实保留。最终根代理及独立代理均恢复并实际执行了a4459b4原字节。当前模块自身的末尾LF身份也按真实6becdaca记录。

## 使用

在此 shared_homogeneous 目录运行：

    python test_shared_control_contraction.py

输入整数/Fraction构造 SharedMoments，再调用 solve_local_moments。直接frame接口接收 U 与单独 displacement=V−U，以保存小于单位尺度ULP的更新。完整 flow=I+increment 仍可能把极小增量舍入掉；flow_increment 接口保留可表示的增量，这两种输出不能混同。

OutsideProvedRegion 表示超出当前充分条件，不等于不可达。EndpointNotReachable 仅用于精确共享端点可达性失败。NumericalRangeError 区分表示/条件数/溢出问题；NumericalConvergenceError 表示测得残差未通过。能量或控制幅度无法表示时不会默认为零。

这是研究参考模块，没有改变生产ridge核心、native ingress或冻结HIA profile。它尚不证明LLM任务收益、真实去中心化训练总成本优势或原生HIA矩阵指数执行。理论详见 ../LOCAL_SHARED_CONTROL_CONTRACTION.zh-CN.md 与 ../SHARED_MATRIX_GEODESIC_PROOF.zh-CN.md。
