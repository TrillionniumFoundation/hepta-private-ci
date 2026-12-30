# ALTER 作者小矩阵复演：独立执行前源审（v1）

## 审查结论与身份

本次只读审查没有运行或导入被审源码、NumPy、SciPy，也没有矩阵实验、模型或 solver 调用。检查时 qualification 目录不存在。四组作者数值判据及迁移数学稿未见数学阻断；存在一处需要执行前对齐的“禁止 fallback”合同差异，见下一节。本文不把尚未运行的预声明写成成功复演。

- 协议：PROTOCOL.json，5307 B，SHA256 `429abdcc8faa27dca38a6bfebf34bf489e3a657a0caae147bb90c75670f887e2`。
- 入口：run_reproduction.py，9727 B，SHA256 `fe2e54f5a6fabec23a5556b2a263c9f06181b1f0f3e82cc837e485b422c2c73f`。
- 数学稿：PORTABILITY_THEOREMS_ZH.md，4818 B，SHA256 `7d4f2212f273c15a101f7f818b1ee0810752f16931920824bf978742252ed1a5`。
- 作者版本：lzrbit/ALTER，commit `770e482888011db216801645a3971f4627831254`，MIT。

独立用标准库读取并重算全部 19 个输入的长度和 SHA256，全部匹配。7 份原作者 Python 与 replay 的 AST 在仅删除 future annotations 节点后相等；逐字节比较也恰好仅有声明的 6 个 import 删除，__init__ 不变。7 个源码及 LICENSE 的 Git blob SHA1 均匹配已冻结来源声明。此次核查验证本地字节与已声明 Git 对象身份，未重新在线抓取仓库。

## 唯一执行合同问题

协议声明 numpy_fallback_allowed=false、scipy_generalized_path_required=true。原作者 example 的 try/except ImportError 会把 ModulePath 置空，并在后面实际执行 NumPy 广义路径替代计算。当前 wrapper 只在整个 example 返回后才检查 ModulePath is not None 和 NumPy/SciPy 版本。

因此当前源码能拒绝 fallback 结果获得 PASS，但不能保证缺失或导入失败的 SciPy 不触发 fallback 计算；错误版本也可能先运行作者矩阵再被拒绝。这与“完全不执行 fallback、固定版本后才运行”的严格执行合同不同。建议在作者 example 前，明确导入并核对规定 NumPy/SciPy 版本及固定 replay 的 ModulePath；任何失败立即结束，不调用 example。作者源码无需修改。修正应保存本 v1 为未执行审查版本，重新冻结 wrapper 与协议，不覆盖旧身份。此次审查没有代为改源码。

## 四组判据实际能支持什么

P1 独立求解 dense 正规方程，并检查 BA′ 与解的差、正规方程残差、20 个固定 RNG 后续扰动及该实例数值 rank=4。20 个随机扰动是有限检查，不能自行证明全局最优；全局结论来自 μ>0 时 M 正定的解析推导。此处残差变量名 grad 不构成梯度训练。

P2 在固定 41 点 geomspace 上检查保护能量非增、新响应误差加 μ 范数项非减，并在 s=0.3、1、3 检查有限差分斜率。它验证该实例固定点集，不把三个数值斜率当连续全域证明；斜率 dF/dTg=-s 的比值解释还要求分母导数非零。

GE 比较官方 SciPy ModulePath 与直接 solve，并比较输出空间 Tn/Tg。固定 24 输入维、16 输出维、4 个因子槽、40 新任务输入、200 保护输入、seed=0 均与原 example 相同。该例采用矩阵二阶矩，不含机器人 rollout 或神经网络前向。

fam 同时检查 O4 保护基响应与 RegMean(alpha=1) 和 ridge(s=ng/nnew,mu=0) 的一致性。AlphaEdit 在同一例子中被调用并打印度量，但没有单独的等价性通过门；协议已明确这点。四组布尔量及总 ok 必须全真，作者容差未改。

## 迁移数学逐项核对

J 的唯一 dense 解 W*=SCnM⁻¹=B(ACnM⁻¹) 正确。固定 B 的可表达性不等于普遍保持数学秩：rank(W*)=rank(SCn)≤rank(S)；Cn 正定时恢复等号，文中的奇异二维例确实降秩。

令 H=M⁻¹ᐟ²CnM⁻¹ᐟ²，0≤H≤I，则 W*M¹ᐟ²=SM¹ᐟ²H，故相应加权 Frobenius 范数不增；不能推出普通范数不增。文中 ε 族的 M、det M、W*、Tg(W*)、J(W*)、J(S) 以及单位探针响应均按代数手算核对一致。μ 随 ε 改变的限定已写清。正则项给出的 ||W*||²≤||S||²+(s/μ)Tg(S) 也成立。

这里的精确最优性是已给定任务 LoRA 响应与二阶矩损失的最优性，不是新任务正确答案、非线性 NDU 或真实 checkpoint 收益最优性。旧 TRAIN 固定表示/预算的不可达结论不能被换一种闭式优化器绕过；原生浮点路径仍有独立合同。

## 资源与证据边界

源码设置 512 MiB 地址空间、20/25 CPU 秒、60 秒 wall、单 CPU affinity、nice≥10、BLAS 单线程、4 MiB 单文件，并把新输出放在 create-only qualification。外部进程、网络连接及输出目录外写入有 Python 审计拒绝；这不等于完整操作系统级隔离证明。协议如实只按版本信任数值依赖，没有声称全部二进制依赖逐字节锁定或 cgroup OOM 计数。

本审查不替代唯一实际执行回执、实际导入来源、所有判据值、资源终态或前后输入 SHA。对上述 fallback 问题修订后，应只核唯一 diff 与新身份，再由 root 决定执行；不得从本执行前审查推导数值 PASS。
