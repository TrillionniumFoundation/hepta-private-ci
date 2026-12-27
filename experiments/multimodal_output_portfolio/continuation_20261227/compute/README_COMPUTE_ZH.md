# R2 / R3 实际计算与回收记录

日期：2026-12-27；时间戳采用 UTC。六个预注册训练任务已完成并回收，归档完整SHA256、CRC、内部清单、候选参数和科学源码身份均已核验。Colab已COLLECTED且资源释放回执为released。新MNIST尚未下载或解析。

## 实际科学成本

| 研究 | seed | 资源 | 科学wall秒 | 科学CPU秒 | 峰值RSS MiB |
|---|---:|---|---:|---:|---:|
| R2 | 1103 | Colab qiqian CPU | 170.797514 | 169.409238 | 371.969 |
| R2 | 2207 | Pocket4 operator CPU fallback | 69.427723 | 69.035225 | 360.355 |
| R2 | 3301 | Pocket4 operator CPU fallback | 69.542151 | 69.065122 | 361.305 |
| R3 | 1103 | Pocket4 operator CPU fallback | 6.144959 | 6.104526 | 447.102 |
| R3 | 2207 | Pocket4 operator CPU fallback | 4.971186 | 4.941284 | 447.344 |
| R3 | 3301 | Pocket4 operator CPU fallback | 4.936540 | 4.931000 | 446.863 |

逐任务科学wall之和325.820073秒，CPU之和323.486394秒。任务存在并发，wall之和不是端到端经过时间。分配、下载、回收和后续路径资格另行记录；未取得计费API数据，未估算货币成本。

完整阶段成本、环境、输入身份和训练指标见[TRAINING_COMPUTE_SUMMARY.json](TRAINING_COMPUTE_SUMMARY.json)，各worker下载准备成本见r2_seed*_receipt.json与r3_seed*_receipt.json。

## 资源选择与阻断处理

首轮检查六个provider/account组合，Colab tomas CPU当时ready。原730KB单源包被COLAB_SOURCE_LIMIT_EXCEEDED拒绝，随后inspect为REQUEST_NOT_FOUND，该身份未调用execute。未修改资源限额。包装调整为约36KB固定公开输入下载程序，科学核心仍保持277bc4完整SHA。每个输入分片、完整归档和白名单成员均逐SHA核验。

再次提交时tomas出现其他活跃runtime。全池复核找到Colab qiqian CPU ready，明确使用空闲账户分配新实例，没有接管其他实例。R2 seed1103实际在qiqian CPU执行成功并完成收集/释放；其余五任务在Pocket4新隔离目录执行。Pocket4初始24逻辑CPU、约11GiB可用内存，科学并发上限3，各BLAS单线程、nice=10。SciPy仅安装至任务专属venv。

证据：[INITIAL_COMPUTE_OBSERVATION.json](INITIAL_COMPUTE_OBSERVATION.json)、[SOURCE_PACKAGING_REJECTION.json](SOURCE_PACKAGING_REJECTION.json)、[REJECTED_PLAN_INSPECT.json](REJECTED_PLAN_INSPECT.json)、[ACCOUNT_BUSY_PLAN_REJECTION.json](ACCOUNT_BUSY_PLAN_REJECTION.json)、[POOL_READINESS_FOLLOWUP.json](POOL_READINESS_FOLLOWUP.json)。

## 源码、环境和原件

R2科学源commit277bc4187d18008498b11e3df8ff4458b1024699，固定生成器下两个直接root-moment控制策略和固定matched RN训练基线。R3科学源commit8a617596112898a23aaeba0fdc8ff7aa511c61d7，生成器与控制器联合训练两个固定arm、每arm272更新。均只使用原1078训练行。

Colab实测Python3.13.18 / NumPy2.4.6 / SciPy1.16.3；Pocket4 R2为Python3.14.4 / NumPy2.3.5 / SciPy1.18.1，R3只依赖NumPy。环境差异已保留，不假定跨环境逐位再现。

原始归档r2_seed{1103,2207,3301}_artifacts.zip、r3_seed{1103,2207,3301}_artifacts.zip及各*_receipt.json均在本目录。解包候选在results/r2_seed*/result、results/r3_seed*/result。各结果上级COLLECTION_VERIFIED.json记录回收校验。发布大文件时遵守仓库原有分片策略，完整归档SHA不得改变。

实际命令公开投影：[EXECUTION_COMMANDS_PUBLIC.json](EXECUTION_COMMANDS_PUBLIC.json)。Colab完整生命周期、实际资源和释放：[COLAB_LIFECYCLE_PUBLIC.json](COLAB_LIFECYCLE_PUBLIC.json)。操作机五任务终态及日志：[OPERATOR_PROCESS_RECEIPTS_PUBLIC.json](OPERATOR_PROCESS_RECEIPTS_PUBLIC.json)。公开投影仅替换文件路径/运行端点，原digest仍指原回执，未声称脱敏字节等于原回执。文件名含LOCAL的文件保留在本地，不作为公开发布集合。

## CI处理

旧本分支cef的架构run52084141607在两个qualification取消后，汇总任务仍queued。普通cancel被接收但数分钟后未终止。再次核对run ID、旧head、本分支后，仅对该旧run调用官方force-cancel一次，即时回读completed/cancelled。未更改required gates，未取消其他线程或新head任务。证据见[CI_STALE_RUN_CANCEL_INITIAL.json](CI_STALE_RUN_CANCEL_INITIAL.json)及[CI_STALE_RUN_FORCE_CANCEL_CONFIRMED.json](CI_STALE_RUN_FORCE_CANCEL_CONFIRMED.json)。旧run关闭不代表最新候选CI已通过。

## 解释边界

本批提供真实训练完成和可复核训练内改善。新数据泛化结论仍需全部候选和评价协议共同封存，以及最终候选实际路径资格通过后的新MNIST评估。模型仍输出digit token与8×8灰度图，不宣称完整自然文字、声音或视频模型已完成。
