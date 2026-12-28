# 单次真实 Colab 数学求解：科学产物与平台失败

科学源码固定提交为 `794128383861a55aa6f1bac04ad60651e16d1a87`，manifest 为 `118e4014a0d96d51007aab43ed102ee9e7e319fe228af03e118159ecb996c4da`。原请求为 `pft-local-field-fit-95e8-v1`，provider 请求为 `hc-9afdd580d282c6b2545fbd43fe4bc6ce7b5d176e`，adapter job 为 `e9dc508c-89fa-4572-b32f-2086596cd0ca`。5 个私有输入共 201,887 字节，传输包为 204,222 字节。

## 科学子进程

`TASK_RECEIPT.json` 记录 `completed=true`、`fit_attempts=1`、`all_cached_checks=true`；没有模型调用、自动微分调用或第三面板读取。`RESULTS.json` 的七项固定缓存检查均通过。

| 项目 | 原始数值 |
|---|---:|
| teacher 单元 / hidden 维度 | 33 / 128 |
| 完整缓存路径概率 | 0.9510000587379409 |
| 理想系数能量 | 0.14124691277532236 |
| F32 目标向上舍入后的系数能量 | 0.14124693960289977 |
| 公共边界乘子 | 0.5182627665376829 |
| 理想 F64 解的最大驻点残差 | 3.469446951953614e-18 |
| 理想 F64 解的浮点对偶 gap | 0 |
| 部署 F32 目标向上舍入解的浮点对偶 gap | 2.682757743732722e-8 |
| 部署解相对于同一下界的 gap 比率 | 1.899339030510431e-7 |
| 最小 / 最大半径平方 | 163.9754171977546 / 1035.7542917759076 |

每个 teacher 中心只激活自身单元，中心 gate 为 1，中心修正等于封存振幅；16 个保护中心的全部 gate 为 0。这里的能量是状态相关单元的系数代价，不能与此前单一共享输出头的 Frobenius 能量直接比较。部署解的 gap 来自向上舍入后能量减去同一问题的浮点对偶下界；它不等于理想 F64 解的零 gap，以上区分已由独立审阅的 210 项检查验证。驻点和 gap 属于有限问题的浮点诊断，不是严格区间最优性证明。

实际云环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、一个 CPU 亲和核和一个 BLAS 线程；它与此前 ROG 固定环境不同。`FIELD.npz` 为 20,576 字节，SHA256 为 `14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c`；`RESULTS.json` 的 SHA256 为 `dd658e7898789dbd41f9520c68f911b0485ebe6a642b16a10bf782dc0ed2f256`。下载后的字节逐项与平台 artifact manifest 核对一致，没有重新拟合。

## 平台整体仍然失败

派发前的两次 plan 失败也保留：一次因调用者显式声明平台保留的输入回执 artifact 名而拒绝；另一次因原先空闲的账号已出现现有 runtime，而返回 `NO_READY_ACCOUNT`。随后只读 inspect 确认原请求为 `REQUEST_NOT_FOUND`，才明确选择另一个实际 ready、active runtime 为 0 的账号建立本次唯一绑定。没有对已绑定或状态不确定的任务换身份重启。同期三个 Kaggle 账号均返回 `HTTP_ERROR`、未认证和 not ready，未在 Kaggle 派发。

平台终态是 `failed`、`compute_succeeded=false`，回收状态是 `COLLECTED`。科学子进程的成功字段不能覆盖平台状态。

平台确认执行前全部输入字节身份正确；执行后的 `all_file_bytes_unchanged_after_child` 为 null，router 记录 `input_verification.state=not_confirmed`。同时，成功分支没有生成已声明的 `FAILURE.txt`，平台把它列为缺失 artifact。原始回执和上述失败完整保留。

释放后，使用原 job ID 的只读 adapter local status 请求明确返回 `Conflict/profile_identity_changed`。本次没有改变 profile 或绕过该拒绝，因而未取得更详细的执行后检查错误。Python 导入可能产生 `__pycache__` 只是解释假设，不能写作已证实原因。已闭合的证据范围是：事前源码/输入身份、单次科学子进程产物、下载字节身份和任务资源释放。执行后的平台输入完整性没有闭合。

## 成本与释放

| 已测量阶段 | 秒 |
|---|---:|
| fit 墙钟 / CPU | 0.175909084 / 0.166439177 |
| 科学 wrapper 墙钟 / CPU | 0.542340393 / 0.532158869 |
| execute，含分配、绑定、传输与状态观察 | 121.549946014 |
| collect，含回收与释放 | 18.059545780 |

资源回执确认 60 秒子进程墙钟配置、CPU 软/硬限制 45/46 秒、地址空间 1 GiB、单文件 4 MiB、nofile 64、单核亲和与 nice 15。它没有声明 cgroup 或整个运行时的总量配额。

平台于 2026-12-21 14:46:12 UTC 返回 `phase=released`。owned kernel 和 owned runtime 均为本任务资源；runtime submit、kernel submit、release submit 各为 1。没有重开不确定身份或清理他人的运行时。账单金额未核对。

## 结论范围

缓存检查只用固定 teacher/protection 选择几何和振幅；第三面板仍未由本次拟合任务读取。全词表实际模型、旧面板风险、自由生成、F32 部署和新的未见面板结果，必须由下一次单独冻结的实际运行判断。本次不证明普适全权重恢复、基础模型训练或去中心化训练提速。
