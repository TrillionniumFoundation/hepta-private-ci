# HIA 原生 Call／Put 漂移应用：实际互操作核查

**已在真实 native image 上执行 64 个拟合参数漂移案例和 6 个拒绝案例。**
140 次 Core 观察与 140 次 native 观察全部符合独立有理数 RN-even oracle，
同时核对完整输入、输出缓冲区身份。这里复用了主仓已经存在的整数 HIA 软件 binary64 算术，
把 HCSN 的五参数漂移落实为可以实际执行的原生算子。

## 1. 数学和机器接口

从 `coupled_force_20261225` 的冻结模型取出

\[
\mu_{i,j}(x)=\phi_{i,j}^{T}w-\kappa A(x)-\rho\Pi(x),
\qquad \kappa,\rho\ge0.
\]

其中 \(A\) 和 \(\Pi\) 是已经在该模块构造并冻结的 Call／Put 字段。
本模块消费其 binary64 数值，应用实际拟合系数；没有把金融曲线生成步骤冒充为原生执行。
五个输入坐标是

\[
a=(1,u_1,u_2,-A(x),-\Pi(x)),\qquad
\theta=(w_0,w_1,w_2,\kappa,\rho).
\]

`codec.py` 检查已声明的系数盒、输入范围和有限漂移范围，将两组五维数值各补 48 个精确零，
直接调用未修改的 `f64_dot53_rne`。
输入由 53 个 little-endian binary64 字段和 53 个系数组成，共 848 bytes；输出为 8 bytes。
每个乘法与加法分别进行 round-nearest-ties-even，累加初值为 `+0`，没有 FMA。
补零顺序是机器契约的一部分。

独立 oracle 来自主仓已冻结的 `REFERENCE.py`，用 `Fraction` 和有限编码格点搜索实施舍入，
不复用 HIA 的 shift/jam 算法，也不调用 NumPy、Torch 或 libm 实现舍入。
正常向量的 Python 有序运算与该 oracle 逐位一致。
NumPy 的既有 reduction 路径与此顺序的最大实际差为 \(1.11\times10^{-16}\)；
因此没有宣称任意 BLAS/FMA reduction 的逐位等价。

## 2. 实际案例来自哪里

`EXPORTED_VECTORS.json` 从已经完成的 `fisher_update_20261225/RESULTS_CPU2.json` 读取 32 个拟合结果：

- 16 个显式 Fisher 拟合，每个取 3 个固定样本／窗口／网格节点，共 48 例。
- 16 个解析 L-BFGS 拟合，每个取 1 个固定位置，共 16 例。
- 对每个训练数据集重新生成并核对原 panel 的数据摘要；不进行新拟合，也不重新选择参数。

这些参数来自真实执行的**合成有限 CTMC 训练实验**，不是自然数据大模型权重。
导出开销约 0.795 秒，包括 8 个数据集的重新生成、8 次教师状态计算、32 次原 NumPy 漂移场计算、
64 个选定位置的编码和 70 个独立 oracle 案例。执行资格核查阶段自身不导入 NumPy 或 Torch。

6 个拒绝案例覆盖：输入长度不足、输出长度不足、首字段 NaN、无穷系数、补零区 NaN 和有限数溢出。
所有拒绝均保留整个原输出缓冲区，读取缓冲区也保持不变。

## 3. 原生结果

| 项目 | 实测 |
|---|---:|
| 正常漂移向量 | 64 |
| 拒绝向量 | 6 |
| Core 观察 | 140 |
| native 观察 | 140 |
| 与独立 oracle 不一致 | 0 |
| native `.so` 大小 | 34,640 bytes |
| 导出阶段 wall time | 0.795 秒 |
| 完整资格核查 wall time | 18.640 秒 |
| 协调进程 CPU time | 4.787 秒 |

每个冻结案例通过官方 `HIAAgentService` 工作负载路径执行两次 Core 和两次 native。
执行顺序为：冻结工作负载、导入已有 HIA、Core admission、直接发射机器码与 GNU ld 链接、
encoding check、真实 native/VM 运行以及整缓冲区观察比较。
新 native image 的 SHA256 为
`2f575ec4cae3188df7ab9258431ba464c100bb89245357b014c8036c68aaee64`。

完整结果见 `ACTUAL_NATIVE_RESULT.json`、`SUMMARY.json`。
128 次正常 native 调用的记录延迟中位数为 8,593 ns，范围 8,402–80,118 ns。
这是本次有限资格核查内的调用诊断，包含接口路径的影响，不能代替端到端训练速度比较。

## 4. 编译器和资源来源

数值程序固定来自 `hepta-private-ci` main 的
`583079ad13a8a8359771a5115ea927cf1f196b48`。
`UPSTREAM.json` 记录原始路径、Git blob 和 SHA256。

编译器固定为 `TrillionniumFoundation/Hepta` 的
`4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3` 中的既有文件。
310 个原 Python-package 文件的集合摘要与原 RN64 资格记录精确相同：
`b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54`。
203 个 support 文件也逐一匹配。
独立 `hia_episode_root_coin.py` 不在原资格包中，本实验没有加载它。

首次启动发现该最小源集合没有 `pyproject.toml`，官方 loader 因而选择包内 `hepta/_data`。
旧资料的资源只处于根 `docs/examples/tools`，所以首次运行在编译前失败。
本模块按已有安装布局复制同一批已固定资源至 `_data`，未修改 loader，未伪造 checkout 标记。
最终运行目录是 310 个 package 源、203 个原 support 文件和 203 个逐字节相同的安装资源副本，合计 716 文件。

运行环境为 Python 3.12.16、jsonschema 4.26.0、Linux x86-64、CPU 5。
实际 linker 是 GNU ld 2.44，身份在 `PROTOCOL.json` 和 `BUILD_RECEIPT.json` 中一致。
它与原 RN64 历史运行所用的环境不同；本目录保存本次新编译、新执行的独立证据。

## 5. HIA 在当前方法中的作用

这次工作把“学习结果是五个浮点系数”连接到“已钉住输入布局与算术顺序的原生执行”。
HIA 已能承载 binary64 的软件算术语义，并通过既有字节 ABI 应用实际 Call／Put 漂移系数。
其原生能力不应再被笼统描述为“只能处理整数，无法执行浮点数值”。
更准确的描述是：Core 仍采用已建立的整数／字节操作，RN64 层在这些操作上实现可核查的 binary64 计算。

HIA 的执行、边界检查和制品身份有助于参数编辑后的部署一致性。
学习目标、跨层信用分配、可辨识性和完整优化器则由数学模型与训练方法决定。
本次没有执行模型发布／slot adoption，没有更改在线模型。

## 6. 仍需要实现的相邻环节

| 环节 | 本次状态 | 下一项具体缺口 |
|---|---|---|
| 五参数漂移应用 | **已实际原生执行** | 去掉 48 个补零坐标的专用接口，另做相同语义核查 |
| Call／Put 字段生成 | 消费已冻结字段 | 将曲线函数及范围控制接入原生实现 |
| SG 转移率与完整过滤 | Python 参考实现 | 原生稳定 `expm1`／除法、Poisson／reset 转移和质量控制 |
| Fisher 信息矩阵 | Python 解析实现 | 原生概率归一化、敏感度、除法及小矩阵装配 |
| 盒约束二次步 | Python 已核查 | 原生线性求解／主子矩阵处理／KKT 复核 |
| 生产参数消费 | 候选链已另有 Rust 核查 | 连接同一数据与模型契约、回滚与正式采用策略 |

在固定 main 的 RN64 资格菜单中，已经完成的算术入口是 add、multiply、dot53。
该有限菜单没有给出完整 Fisher／QP 或训练过滤器的原生资格证据。
本次有限工作负载也不构成全语言 soundness、任意 buffer aliasing 或整个编译器 refinement 的证明。

## 7. 重现和证据

```bash
python restore_compiler.py --git-checkout /path/to/Hepta --output /tmp/hia-drift-compiler
PYTHONDONTWRITEBYTECODE=1 taskset -c 5 python -I qualify.py \
  --compiler /tmp/hia-drift-compiler --output /tmp/hia-drift-new-run
```

现有本地固定源集合也可通过 `--source-directory` 输入；全部原文件仍须匹配逐文件 pins。
新输出目录必须不存在。当前协议绑定本次 linker、CPU 及源文件；换环境应建立新的明确协议版本。
`export_vectors.py` 消费原拟合 panel 和冻结依赖，已存在的向量文件不会被覆盖。

`NATIVE_EVIDENCE_V2.tar.gz` 保存完整 77 个原运行文件，共 4,601,179 bytes，压缩后 581,183 bytes。
archive SHA256 为 `5ff81dbed7f68f55b0278205a5ead71e3e2590061af1a3bf7091dcf51b1f011f`。
其中包括原生镜像、全部观察、工作负载、官方成本账本、工具 journal 与 service 制品。
每个成员均与原运行文件逐字节复核。

`FAILED_PREFLIGHT_V1.tar.gz` 保留资源布局修复前的失败、源和旧协议，Core/native 调用均为零。
`PREPARATION_FAILURE.tar.gz` 保留冻结前拒绝用例的一个越界 NaN 字面量及修正原因，未进行原生调用。
原失败没有被计作成功运行，也没有从记录中删除。
