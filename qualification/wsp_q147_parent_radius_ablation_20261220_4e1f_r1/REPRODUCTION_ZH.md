# cap 消融的字节恢复与运行限制

137项输入清单SHA `d6a31a74b3869762e11ab0025ad7546c907e0cf71e658b8903c53b4fa716a8cb` 与对照完全相同。全部14,403,511字节已从以下既有私包逐成员解压核对：

`Hepta_NDU_Opportunity_Q147_Construction_Bounds_20261220_R1_Private_Evidence.zip`，21,245,248字节，SHA `577971aaaf086283d252248b262ce5e4a70961241637373f159ba44523b4bec1`。

| manifest逻辑根 | ZIP前缀 | 项数 |
|---|---|---:|
| r3 | `inputs/r3/` | 128 |
| diagnostic | `events/01_reference_advantage/` | 4 |
| screen | `events/02_target_screen/` | 5 |

每项相对path接在对应前缀后即为准确成员。完整私映射 `private/INPUT_ARCHIVE_MAP.private.json` 为37,831字节，SHA `339d1e1218469014cb205309b775484af6791c56945d736d93fe1f3e9da1189d`。公开汇总为 `INPUT_RECOVERY_COVERAGE_PUBLIC.json`。新增科学输入在旧包之外为0；新源码和输出完整保留在本cap目录。

原R3完整ZIP另已保存，但本事件所需声明闭包已在四事件ZIP中，不依赖猜测原R3包顶层目录，也不要求复原整个旧工作区。

## 不承诺任意环境直接重跑

恢复字节不等于恢复数值环境。`NUMERIC_PROFILE_FROZEN.json` 约束Python/NumPy/SciPy、BLAS二进制SHA、round-to-nearest、六个线程变量和CPU0。私包**不是完整OS或Python镜像**；系统运行时须另行满足这些身份。环境不符应停止，不能修改profile哈希或降低验收。

原绝对路径仅描述原执行。授权复现时明确配置 `--r3-root`、`--diagnostic-root`、`--screen-root` 到恢复的三个逻辑根，保留内部相对布局和字节；不能把旧绝对命令原样复制到任何机器便宣称可运行。

本事件已有RUN_STARTED、拒绝末点及RESULT，禁止直接覆盖。授权复现须另建独立目录/事件，核对冻结源码和所有输入，登记新命令、路径、运行时和成本；不算原运行续跑或另一批新数据。

本协议SHA `242149e8efff66bef9b192f0af9dd51ac79335dac5654ea44565769daa076275`；SOURCE_FREEZE SHA `de0b0d38df664d18a99be0a9ffb9e956bf5db3b233ab5092056f56b8a10d1a93`。原Actor/求值器复制依赖、模型、hidden、目标路径和末x仅私存；公开Git保留新代码、推导、匿名结果及身份，完整复现需私证据授权。
