# P15 固定候选 SSE 区间：唯一编译与资格结果

## 1. 已取得的结果与适用范围

本片完成一次独立编译和一次冻结资格事件。实际输出为 **16/16 面包含此前同一浮点系数的精确物理 SSE、4/4 预先固定候选的区间上端严格低于已保存旧设计下界、320/320 检查为真**。四个固定面依次为 Cell 4/5/6/7 的 3/3/2/3；本次没有求解、重选面、生成 target、模型前向或训练。完整检查原件见 [checker RESULT](execution/qualification-v1/checker-output/RESULT.json)，实际原生计数见 [native RESULT](execution/qualification-v1/native-output/RESULT.json)，源及输入前后身份、进程成本和实际结果见 [控制 RESULT](execution/qualification-v1/RESULT.json)。

这里的快检查复用了此前完整的 rank、KKT、选面、实际浮点候选精确 SSE 与旧设计精确 lower 资格。它补充相同已保存系数的保守 SSE 包络，**没有重新取得这些不同命题的证明，也没有替代真实 source owner、运行授权、采用、泛化或收益资格**。这些依赖和旧证据身份原字保存在 [输入清单](input-bundle-v1/INPUT_MANIFEST.json) 与 [推导](candidate-v2/THEORY_INTERVAL_SSE_20261221_ZH.md)。

## 2. 实际执行身份

| 事件 | 唯一 durable job | 终态 | 实际科学调用 |
| --- | --- | --- | --- |
| 编译 | 1a29f2c55ac-d253-c416 | succeeded / exit 0；无取消、超时或自动重试 | 1 次 rustc；0 数值核心、0 checker 执行 |
| Q | 1a29f2ff89c-d253-c473 | succeeded / exit 0；无取消、超时或自动重试 | 1 次区间核心 + 1 次保存精确参照检查器 |

两份原始 start 和 authoritative status 均完整保存在 [authority-v1](execution/authority-v1/)。保留原工具 JSON 文本，未将大于 2^53 的请求指纹经 JavaScript Number 再序列化。编译后才形成实际 ELF/runtime/authority 绑定；Q 使用这份 [BINDING](compile-and-binding/qualification-binding-v1/BINDING.json) 和 [实际请求](compile-and-binding/qualification-binding-v1/H_REQUEST_QUALIFY_V1.json)。

实际 ELF 为 4,415,136 字节，SHA256 为 571e3cda461821e2c2902055cfe9582c703b9f828c760944373a77820e037913。包内保留 [ELF](compile-and-binding/build-v1-codegen1/interval_sse_v1)、其 [运行依赖清单](compile-and-binding/build-v1-codegen1/ELF_RUNTIME_PIN_V1.json)、编译参数与所有原日志。工具链是已核的 Rust 1.95.0，edition 2021、opt-level 3、codegen-units 1；没有 fast-math 或 target-native。

资源位置为实际 ROG 的 x86_64 little-endian Linux。固定合同是 CPU 0、nice 19、CPUQuota 100%、MemoryMax 和 RLIMIT_AS 均 512 MiB、整作业 CPU 60 秒、内部 wall 90 秒、外层 105 秒。编译单个产物限 8 MiB；Q 单文件 4 MiB、总输出 16 MiB。实际准入先核了 Colab/Kaggle：当时选中的 Colab 私有合同只有 45 CPU 秒/60 wall 秒/16 输入，不能承载本次冻结的 60/90 秒与 47 输入；Kaggle 当次未 ready。没有新分配资源、改变账户或配置、读取或恢复 retired Cargo target。[资源与合同原件](runtime/readiness-v1/RESOURCE_FACTS.json)、[云合同范围](runtime/readiness-v1/CLOUD_CONTRACT_SCOPE.json)。

## 3. 包络的是原物理 SSE

每份原始行包含 23 个物理特征字与 1 个目标字，共 2,560 行。程序把保存 binary64 输入解释为其精确二进制有理值，对原量

\[
S(\theta)=\sum_i(a_i^\top\theta-y_i)^2
\]

逐基础运算向外扩张；它没有对 QR 缩放坐标中的中间残差直接授予物理 SSE 资格。与此前整数矩的关系为 \(V_{ij}=a_{ij}2^{d_j}\)、\(Y_i=y_i2^{d_y}\)、\(w_j=\theta_j2^{d_y-d_j}\)，故 \(S=2^{-2d_y}(c-2q^\top w+w^\top Kw)\)。完整推导、零/负零、次正规数和溢出拒绝规则保持冻结原字。[推导 §2–5](candidate-v2/THEORY_INTERVAL_SSE_20261221_ZH.md)。

实际完成 40,960 残差行、942,080 点乘、81,920 平方乘法、1,966,080 端点加法、81,920 端点减法；向上和向下相邻数调用各 2,007,040 次，保存 32 个端点。实际有 10 次浮点环境读数、4 个行为探针，零跨越残差行计数为 0；这不构成对未在本数据中发生的所有分支的动态覆盖。原生输出一共 34 个文件，均原字保留。

MXCSR 起始 00001f80、结束 00001fa2，差异只在允许变化的 sticky exception 状态位；x87 控制字始终为 037f。冻结单线程期间严格 IEEE 求值、渐进下溢及没有内部控制修改仍是推导前提。10 个时点的实际观测不能被扩大为连续硬件监测或全部机器码的形式证明。[native RESULT](execution/qualification-v1/native-output/RESULT.json)。

## 4. 16 个区间宽度与固定四候选余量

下表仅把已保存的有理数字段转成显示小数，没有再次运行核心、矩阵算术、求解器或原精确检查。完整分子/分母、原 JSON 路径和 SHA256 在 [WIDTH_AND_MARGIN_SUMMARY_V1.json](summary/WIDTH_AND_MARGIN_SUMMARY_V1.json)。

| Cell | mask 0 宽度 | mask 1 宽度 | mask 2 宽度 | mask 3 宽度 |
| --- | ---: | ---: | ---: | ---: |
| 4 | 9.53548351390e-12 | 1.09867670517e-11 | 9.74864633463e-12 | 9.51061451815e-12 |
| 5 | 9.14326392376e-11 | 8.90167939360e-11 | 7.57154339226e-11 | 7.55733253754e-11 |
| 6 | 8.76525518834e-11 | 4.73363570563e-11 | 4.71516159450e-11 | 4.76347850054e-11 |
| 7 | 8.00781663202e-11 | 4.29807300861e-11 | 3.99609234591e-11 | 4.03161948270e-11 |

宽度最小 9.51061451815e-12，最大 9.14326392376e-11。所有 16 个区间都包含各自原精确 SSE；这不代表所有 16 个系数都满足 gain 约束。Cell 4/5/7 仅 mask 3 可行，Cell 6 的 mask 1/2/3 可行，分类沿原字节检查保留。

| Cell | 已冻结选面 | 旧精确 lower − 本次区间 upper |
| --- | ---: | ---: |
| 4 | 3 | 2.5020898287443665846416297407399445472122672178347 |
| 5 | 3 | 82.399427058345800715079560016352859171227544862111 |
| 6 | 2 | 19.461416852251101600198554425645575117221023674773 |
| 7 | 3 | 15.019191801748722207733393979041258051018243470994 |

最小余量是 Cell 4/mask 3 的 2.5020898287443666，严格为正。这是相对于**此前保存的旧设计精确下界**的检查结果；本次没有再次计算该下界。[四个 SELECTED_BOUND 原件](execution/qualification-v1/checker-output/) 与摘要保留精确有理数。

## 5. 实际成本分层

以下数值全部取自本事件原记录。CPU、进程墙钟和内层 Instant 分开；子项不得再次累加进已包含它们的整作业总量。

| 阶段 | 实际 CPU 秒 | 实际 wall 秒 | 内存口径 |
| --- | ---: | ---: | --- |
| 区间核心子进程（含环境 guard） | 0.016992 | 0.0963854711 | wait4 peak RSS 13,600 KiB |
| 保存精确参照检查器子进程 | 0.046648 | 0.1132636059 | wait4 peak RSS 24,652 KiB |
| parent 身份前检 | 0.029035737 | 0.0299665090 | parent 工作块，不另计峰值 |
| parent 原字节/IEEE 记录检查 | 0.000724084 | 0.0015800649 | parent 工作块 |
| parent 身份后检 | 0.031813603 | 0.0313358649 | parent 工作块 |
| Q 整个受管理作业，最终控制记录前 | 0.197568 | 0.2789481820 | cgroup peak 35,930,112 B |

原生程序自己的 Instant 是 **0.050114275 wall 秒**，不是 CPU。parent 实际 CPU 为 0.076726657 秒、peak RSS 22,984 KiB；这些记录与启动开销已包含在 cgroup 总口径内。最终控制 JSON 写入发生在表内终点采样之后，但仍处于已确认 exit 0 的外层作业；不能把采样值称为精确的进程退出后总 CPU。[原控制成本](execution/qualification-v1/RESULT.json)。

编译另列：rustc 子进程 CPU 0.334328 秒、wall 0.3860607699 秒、peak RSS 143,316 KiB；含工具链/源/输入前后核验及 loader 只读元数据的整个编译作业 CPU 1.064429 秒、wall 1.4805743052 秒，cgroup peak 375,173,120 B。[编译 RESULT](compile-and-binding/build-v1-codegen1/RESULT.json)。

本次核心 CPU 0.016992 秒只代表冻结候选的区间检查。此前完整精确 checker 的 0.413841 秒包含不同覆盖的原矩、rank/KKT 等工作。两者不能被写成同覆盖检查的普遍加速比，更不能把核心时间写成数据生成、目标构造、QR 求解、确认、模型运行和采用在内的全训练成本。

## 6. 没有新增的资格

16 个 184 字节系数向量保持原字不变。因此此前同模型/同输入的 96 次前向与 CE 0.9382032984669353、正确 21 的原结果继续作为独立证据引用；本片没有新增 CE 或重新取得确认集资格。既有 32 样本已曝光，不能通过改名成为新盲测。

目标仍是标签驱动的解析输出梯度、固定读出逆问题与内部 collocation 目标。本片没有验证外部 AI agent 轨迹模仿，也没有证明全流程不需要 BP。它没有运行或授权来源读取、安装、收益结算或付款。旧精确参照、模型身份与来源关系以 [输入清单](input-bundle-v1/INPUT_MANIFEST.json) 为准。

## 7. 原件、修订与失败记录

V1 源保留在 [candidate-v1](candidate-v1/)；V2 只把 add/subtract/square 两个端点的计数分别移到各自实际运算前，以保证失败前缀不会预先多计未执行的第二端点。成功路径表达式、顺序、输入和门槛没有改动。[原差分](candidate-v2/V1_TO_V2.patch)、[修订说明](candidate-v2/REVIEW_REVISION_V2.md)、[独立静审](independent-review/INDEPENDENT_INTERVAL_SSE_REVIEW_20261221_ZH.md)。

V1 没有编译或运行；本片实际只有上述一次 V2 编译和一次 Q，均成功。实际原 stderr/stdout、34 个原生文件、21 个 checker 文件及全部控制文件完整保留，没有虚构一次失败数值事件。准备阶段出现的 durable inventory 工具拒绝原件保留；该拒绝不证明任意 job 不存在。工具重置后的 runtime V2 是独立元数据冻结，不是重复科学运行。

源历史、协议中的“尚未执行”等文字是冻结时点事实，未事后覆盖；本文和 actual RESULT 记录后来已完成的两个事件。原绝对运行路径与 device/inode 是执行身份，main 镜像及本包只保持内容和 mode，不冒称复制后 inode 相同。可移植重放需要新的明确资源/路径合同，不能直接执行原 create-only 控制器覆盖已完成目录。

## 8. 交付清单

包内保留 47 个输入成员、V1/V2 原源、协议/推导、15 文件独审、实际 ELF、96 项编译器和 164 项 Python runtime 的身份清单、controls、绑定、全部 Q 输出和 H authority。没有复制 552,064,369 字节的编译器/库，也没有将原科学包再次整体混入本片。

[PACKAGE_MANIFEST.json](PACKAGE_MANIFEST.json) 列每个成员的相对路径、字节、SHA256、Git blob 与实际 POSIX/Git mode（自清单除外）。外部 SOURCE_FILE_MAP.json 再列含清单自身的完整可发布路径及原来源；Git 的可执行位与原宿主完整 POSIX 权限分别记录。外层 tar 是运输副本，不是额外科学结果。封包只进行原字复制、完整性核对和已有标量的显示整理。
