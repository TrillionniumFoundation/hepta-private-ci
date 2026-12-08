# 实际 Hepta 隐状态内核：精确增益与浮点边界研究

本轮直接使用已发布 Hepta PRED-1 的原始 `Model.observe`，完成一次六项测试和一次五 case campaign。结果连接了**实际参数 → 真实数增益界 → 精确有理数证书 → 单列的有限 NumPy 轨迹**，不再仅输入手写的外部线性 gain。

研究于 2026-12-08 12:48:53–12:48:54 America/New_York 执行，使用本地纯 CPU。没有模型训练、action head/decoder 调用、真实任务质量评估、生产 adoption 或 RSI 成功主张。

## 1. 冻结与源码身份

- 原仓库 commit：`bd2442cc15755eb5c79178181706693a638e3a9d`。
- 原文件：`scripts/hepta_pred1/models.py`，13,062 bytes。
- 原 Git blob：`896f7f7dc3965030476f00e7b6bf76655480bf00`。
- 原文件 SHA256：`d39e2b2aac855d256c2f0071932b89ce43df4b5a73054a7d9290dfb42ebb41f7`。
- 计划 SHA256：`1712822b0d90b9489aa4a22368dff67b81bf7cf00993fd19347d1e17eb8b2c31`。
- 最终执行前完整源清单 SHA256：`a134ac96b1088a88d1d920533137bb3787202043ad7984be86e4ac10fec7b352`。

独立 recording runner 在第一次测试及任何模型构造之前，核对完整六文件清单、PLAN 侧车、原源码 SHA256 和 Git blob。实验入口自身再次核对六文件清单。`gain.py`、原 `models.py`、`PLAN.json` 和 `test_gain.py` 的原始字节未改动；首次执行前只改 `experiment.py` 的记录、计划读取与输出完整性。完整原件见 `validation/execution/preflight.json` 和 `executed-source.tar.gz`。

原未执行的记录器与旧清单保存在 `pre-review/`。一次编辑工具调用因同一路径同时 delete/add 被拒绝，没有写入任何代码，也没有执行模型；随后用精确整段 replacement 完成编辑。没有把这个编辑失败记作科学运行或训练失败。

## 2. 数学对象

在固定相同输入、隐藏域 D=[−1,1]^H 上，原 GRU 使用行向量 `h@U`：

```text
z=σ(xWz+hUz+bz), r=σ(xWr+hUr+br)
n=tanh(xWn+(r⊙h)Un+bn)
F(h)=(1−z)⊙h+z⊙n
```

Gate 的真实数范围和逐坐标凸组合使 D 不变。非负增益矩阵 A 的行表示输出坐标、列表示输入坐标，因此提取时必须转置原 recurrent 权重。一般 gate 只采用已证明的 0..1/导数≤1/4 界；不把 float sigmoid 的近似值变成声称保守的区间。

当所有 update/reset gate 权重和偏置为零时，z=r=1/2，精确简化为 `A=I/2+|Un|ᵀ/4`。`Fraction.from_float` 精确解释本次已存储的 binary64 系数；`Av≤κv`、v>0、κ<1 为真实数映射在该域和 weighted maximum norm 内的充分收缩证书。完整独立推导见 `MATH_REVIEW.md`。

数值实现包含舍入；上述真实数定理不等于对 NumPy 浮点映射的全局 Lipschitz 证明。有限轨迹另外报告。提取器未覆盖 head、router、外部输入变化、闭环反馈、所有 GRU 参数或生产系统稳定性。

## 3. 实际结果

| 冻结 case | 精确/解析结论 | 实际 NumPy 观察 |
|---|---|---|
| Scalar GRU，Un=1、常门 1/2 | A=3/4，κ=3/4 证书通过 | ±1 各运行 64 步，终态 ±9.523995393362969e−9；有限轨迹相对真实数 envelope 最大超出量为 0 |
| 非正规二维 GRU，Un=[[0,4],[0,0]] | 普通行和界 3/2 不通过；v=(1,4) 时 Av=(1/2,3)≤(3/4)v | 两条 64 步轨迹分别到 ±(5.421010862427522e−20,6.899928434608413e−18)；有限 envelope 最大超出量为 0 |
| Scalar GRU，Un=4、常门 1/2 | F′(0)=3/2；三个固定点 −a、0、a；非零点局部吸引，0 排斥，D 仍不变 | 0.1 的首步扩张比 1.4868766011245198；±0.1 与 0 各运行 128 步，终态 ±0.9575040240772688 与 0 |
| Diagonal SSM，decay=0 和 50 | 每个固定有限 decay 的理想 sigmoid 小于 1；float64 可能饱和到 1 | decay=0 执行 α=0.5，32 步距离 2.3283064365386963e−10；decay=50 执行 α=1.0，两个不同状态保持距离 1 |
| 未改动的 GRU 初始化 | 一般区间界未取得 κ<1，结果为 **INCONCLUSIVE** | 未运行轨迹，未训练、未修改参数；该界不通过不证明该初始化不稳定 |

所有被采样状态都处在声明的 D 内。数学上的三个固定点和吸引/排斥性质来自解析证明，不是从 128 步外推出的结论。该双稳态回路可用于保留记忆；因此不应要求所有 cell 统一严格收缩。浮点 α=1 可以保存旧状态，同时不再响应该通道新输入，具体利弊取决于任务。

**诊断完成与收缩通过是不同字段。** 五个 case 都执行完其预声明检查；双稳态和未改初始化的 certificate.passes=false 正是保留的结果，未被改写为收缩成功。

## 4. 完整性、失败记录与参数原件

- 六项既有测试一次运行 **6/6 通过**，无 skip/expected failure；随后五 case campaign 只运行一次。
- Campaign：**768 次 observe 尝试、768 次正常返回、768 次状态验证通过**。构造六个实际模型：三个 GRU 控制、两个 diagonal 系数及一个未改初始化。
- 测试中另外有三次 observe 调用、四个 batch state rows；这是已执行测试源码的 call-site 计数，不是 campaign 的额外样本，也不是另一个 runtime meter。
- 六个模型的全部 `params` 保存为 **66 份原始字节文件，共 1,024 bytes（128 个 binary64 标量）**。其中包含未调用的 head 参数，以便保留完整实际初始化。每份都有 shape、dtype、C 顺序、长度和 SHA；只读 QA 全部匹配。
- 每条轨迹单独记录初始状态、有效前缀、attempted/completed/validated 计数、异常及终态。case 级失败会留存此前 case，独立后续 case 继续；输入/源身份失败则在模型构造前拒绝。
- 本轮没有出现 case 运行异常。记录器的异常前缀分支已实现并经源码审阅，**这六项既有内核测试没有额外注入记录器故障**；不把未执行的故障测试写成已通过。
- `completed` 计 observe 正常返回；若返回结果越域而被验证拒绝，该调用仍计 completed，validated 不增加。单个进程被强制终止或磁盘不可写时，不保证尚未落盘的最后状态存在；不声称 crash-atomic owner durability。

实验记录器从 PLAN 读取 dimensions、seed 和 envelope 的 kappa，并断言 gate-control 声明匹配参数控制；控制数值、初始状态、步数和候选没有改变。

## 5. 资源与成本

实际环境：Python 3.12.16、NumPy 2.3.5、Linux 6.18.64 x86_64、glibc 2.41。没有申请云实例、GPU 或外部模型 API。

| 计量范围 | 实测墙钟 | 实测 CPU user+system |
|---|---:|---:|
| 六测试完整子进程，含解释器/导入 | 0.266762582 s | 1.198734 s |
| 五 case 完整子进程，含解释器/最终写入 | 0.186150210 s | 1.091425 s |
| Campaign 内部主体 | 0.077168211 s | 0.584702349 s |

CPU 时间包含进程各线程用量，可以大于墙钟；未把它改写成单核速度。内部主体包含来源核验、动态源码导入、构造、参数原件、轨迹和中间报告写入，不含解释器启动和最后一次报告写入。它与完整子进程数据嵌套，不能相加。外层预检/打包、代码审阅、formatter checkout 及工具编排另属工程工作，不伪装成已计入的模型时间。

货币费用、能耗和全环境峰值内存未测量；不报告虚构的 $0 账单或 agent 性能收益。总训练步数、head/decoder 调用、真实任务族和 RSI 收益样本均为 0。

## 6. 格式化与发布边界

遵循原 AGENTS 的 `just fmt` recipe，在独立 checkout 的 `codex-rs` 目录运行；不触碰其它 agent 的活动工作树。使用恢复的真实 justfile/format.py 和绝对 just 可执行文件。具体 formatter revision、命令、输出、退出码以及执行源前后 hash 均记录于 `validation/formatter.json`。

该 formatter 的 Python 选择范围为 scripts/.github 与 sdk/python；本研究位于 qualification，故不能把 recipe 返回 0 夸成 Ruff 已格式化本目录，或 full-repository gate 通过。格式化后不重跑测试。独立参数/轨迹只读 hash QA 不运行模型。

这是实际源内核的研究资格材料，不是完整 daemon 编译/运行、真实 encoder、生产资格、任务收益或 RSI 证明；人工控制参数也不是训练所得的改善。

## 7. 原件与复现

- `PLAN.json` / `PLAN.sha256`：首次执行前冻结的科学条件。
- `PRE_EXECUTION_SOURCE_MANIFEST.json`：真正执行的六源文件。
- `MATH_REVIEW.md`：独立数学审阅及完整范围。
- `results/report.json`：五 case 总报告；每 case 目录含 trace、parameter bytes 和 case 原件。
- `validation/execution/`：独立 preflight、两命令 stdout/stderr/计时/CPU、完整执行源 archive。
- `validation/read_only_QA.json`：结果后只读完整性核验。
- `validation/formatter.json`：最终实际 recipe 与字节桥接。
- `PUBLISH_MANIFEST.json`：可发布文件逐项身份；不包含 manifest 自身以避免递归。

在独立新目录放入执行源 archive 的原文件并安装已冻结 NumPy 2.3.5 后，可以分别运行：

```bash
python3 -B -m unittest test_gain -v
python3 -B experiment.py --output /absolute/path/to/new-results
```

输出目录必须不存在；不会覆盖原结果。原 recording runner 也使用 create-only execution 目录，防止同一记录身份被无声重跑。若修改参数或 PLAN，应另立实验与新身份，不能将新结果写进本次原件。
