# 旧读出可变、posterior 非负残差族：正式续接的独立核验

## 结论

HCSN 与 EWMA 两份实际 2×48 F32 字段均通过**原保存 TRAIN 合同**的独立核验。全部 354 行原 μ、原 RMS 预算 4、两输出居中、q 非负与成对反对称条件保留。未修改的原 guard 已实际执行 NumPy readout，并报告全部观测值落入其误差包围。

本单元针对原归档 HCSN/EWMA 特征的 48 维读出，不把它等同于 Pocket4 的 Laya/E6 训练对象或 ROG 的 speech decoder checkpoint。当前资格不代表新数据质量、理想 posterior 误差包围、原 NDU 全局最优或生产采纳。

| 实际字段 | 全部原约束 | 逐实际两行变化成本上界 | 最小 γ99 认证余量下界 | F32 字节 SHA-256 |
|---|---:|---:|---:|---|
| HCSN | 354/354 | 0.5665910205558266 | 0.00001000027563324433 | `3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff` |
| EWMA | 354/354 | 0.5642674937781871 | 0.000010000217666371625 | `8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e` |

每份字段为行优先 little-endian F32，384 字节。HCSN 实际字节与此前独立 stdlib 预检的 384 字节完全相同。

## 独立核验内容

`independent_recovery_review.py` 只用标准库，从三个原 ZIP 的 IEEE 字值重新恢复原 TRAIN 特征、posterior 两列、parent、μ、RMS 和 354 行身份。它没有运行任何求解器、原 guard、模型或新状态生成，也没有写入新的候选字段。

对 H/E 两路，独立程序逐字核对实际 LP_ARRAYS 的 60 列成本和 354 行约束。score=row1−row0，旧 δ=u−v 进入 row0 的正方向，所以 SciPy A_ub 必须为 `[+sH,-sH,-Mq]`。两路均与原值精确转换后的 F64 字一致；缓冲仍是原规定的 F64 1.1μ，最后实际准入始终使用原 μ。没有把浮点 solver status 当作精确可行性或最优性证明。

随后核验了每个实际 F32 字与保存 x 的原写回公式，确认 `CANDIDATE.f32` 与各自 `FIELDS.npz` 的同名数组逐字相同，parent 字节仍等于原归档。预算从每行每个实际 F32 字的变化累加，不使用理想 δ 或 proposal objective 代替。两个字段每个旧 24 维部分各改变 10 个字。

精确成本为：

```text
HCSN = 10959464222587868836554103 / 19342813113834066795298816
EWMA = 21829041356725998442799175 / 38685626227668133590597632
```

实际两行绝对成本与原 score-difference 成本精确相等；q 两原列的成本严格采用 RMS 之和，没有额外 1/2 或 2。逐行点积通过 Fraction 重算，并使用原 γ99 与 196·2^-1074，复核了原 guard 报告的最小认证余量、最大误差界和预算值。两条历史 wrong-parent-sign 保护 24220104/24220105 均保留。保护旧符号的合同不等于这些符号是真实标签正确，后续质量解释必须继续区分。

## 原失败没有被覆盖，续接没有增加求解配额

原 worker 在 HCSN LP 完整保存 raw x 后发生 OpenBLAS allocation failure，退出码 1；原 RESULT、stderr、执行记录和独立 partial 审阅保持原哈希。不得用后来的 supervisor 成功状态改写这次失败。

正式续接把三个步骤放进顺序、独立的进程：HCSN 保存解 consumer、尚未调用过的 EWMA LP、EWMA 保存解 consumer。后两份 consumer 不导入 SciPy，原 guard 和 materialize/extra-check 函数未改变；独立程序比较了函数 AST，原 guard 整文件 SHA 也完全相同。不是替换数值规则或提高资源上限。

原 1 CPU、1 GiB、累计科学进程 180 秒上限保留。实际三个续接子进程均退出 0，各自终态与资格记录可用；包括原失败在内的累计科学子进程时长为 2.022359266964486 秒。该时间说明本次受限流程已完成，不是训练质量比较的性能基准。

| 计数 | 实际值 |
|---|---:|
| 原 HCSN LP | 1 |
| 续接 HCSN LP | 0 |
| 续接 EWMA LP | 1 |
| 本编辑族合计 | 2 |
| 之前原 primal 与独立 Farkas 单元合计 | 4 |
| 本轮我们已确认的累计 LP | 6 |
| 上游 UNKNOWN 请求计数 | null，未擅自改成 0 |
| 此次独立正式输出核验的新 LP / 新状态 / 原 guard 重跑 | 0 / 0 / 0 |

## 身份链

续接根目录为 `joint_positive_v1/recovery_v1/`；实际产物位于其 `actual_once/`。

| 原件 | SHA-256 |
|---|---|
| 原失败 RESULT | `8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d` |
| 续接 SOURCE_FREEZE | `3b83c86f878f60e7b32ee8cba2bdeafae87652247970c578013034b54ab15bb8` |
| CONTINUATION_RESULT | `aea97c41cb8f4b85c9e19b280f388a50490b6d80c5684e795d9230ade20a5cbe` |
| HCSN QUALIFICATION | `1dffabd57ef13895019ec3f790645689165c9f943f471781757e81cc1f2eec8e` |
| EWMA QUALIFICATION | `ef997fcdeaf0c88562ef22b57c72023291049b0438084cf184eb3341c9cd95e6` |
| 新 EWMA RAW_RESULT | `c9ae42d0b24c100f2f96e0225f8d73e1feb1fe68dadd002d2680f58abc6709b8` |
| INDEPENDENT_RECOVERY_REVIEW.json | `b69151163ae7531edb8fdf2f74efb8fb3dc9b0afad01fe81a290b4e54aa2d504` |

正式 owner 的持久作业为 `1a2cbe3e81a-13a23-404d`；独立正式核验为 `1a2cbe65c2d-13a23-4092`。两者均查询到 succeeded、exit 0、durable output、terminal publication confirmed；实际科学步骤仍以各子进程状态和资格证据为准。公开回执只保留字段白名单，不包含启动 nonce。

## 继续与停止条件

现在可以冻结这两份已经合格的实际字段，进入另行准备的新 seed 六 family 验证协议。不能继承旧候选在旧面板上的 numeric/ideal-q 检查，不能用旧 loader 常量绕过字段身份；必须绑定新字段、新观察和独立角色表。

这个新族允许旧读出变化，所以此前 fixed-old24/nonnegative-q12 的精确预算不可行证明仍然成立，且没有排斥当前族。该证明避免了继续在原封闭子空间重复求解；当前结果说明扩大后的有限编辑族在保存行上存在实际 F32 可行字段。是否改善新数据能力必须由后续冻结验证回答。任何失败都保留结果并按该协议停止，不用再次拟合同一面板来冒充留出成功。
