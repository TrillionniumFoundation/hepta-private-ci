# 公共核心 4bdada：四组完整 Colab 兼容证据

一次实际 Colab CPU 请求 `hcsn-f7fe-common-core-compatibility-colab-v1` 使用共享核心 `4bdadaf7d96d28bd394470d679a4b672bd54994e881fd859e913ae1baa0513d8`，通过四个原完整资格驱动，合计 **56989/56989**。核心来源提交 `c163eab353dd98356bfe4a7c7d5dd99355f91943`，Git blob `a97e544ef71c4530ae34ed08f981cd59e7283179`。这不是用上游 34 个构造检查替代完整控制面板。

| 原完整面板 | 正例 | 拒绝检查 | 实际通过 |
| --- | ---: | ---: | ---: |
| single-cell | 34 | 24 | 3265/3265 |
| rate | 13 proposals + 8 sensitivities | 12 | 753/753 |
| coupled | 12 | 27 | 3216/3216 |
| tree | 21 | 33 | 49755/49755 |

44 个数学输入中 32 个文件与旧冻结全字节一致；四组仅更新 core、协议/manifest 绑定，rate 另在执行前采用中性资源元数据。案例、候选、独立参考、资格驱动和数学门保持原字节或原字段值。每个原驱动只执行一次；实际 285 次 entered = 101 reference + 88 candidate + 96 guard。四个 child 均 exit 0、reaped，全部输入前后原字节相同。

## 真实执行身份

实际 provider 是 Colab；HeptaRuntime 的连接主机负责编排与回取。`process_local_cpu` 表示提供者进程内部 CPU。原冻结中的 local fallback 只是早先 proposed 元数据，本次在原输入之外另冻 Colab 资源合同，没有改写原输入身份。

实际环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，未安装依赖。整个套件共用 540 秒科学 deadline，每个 child 使用 min(原 540 秒, 全局剩余)；公共资源档 `public-ml-600s-work1g-art32m-v1` 的 provider 上限为 600 秒。实际全局 science 37.950648656 秒，含打包 38.762898783 秒。

提供者最终 COLLECTED，自有 runtime/kernel 均已 release confirmed，一次释放。旧 entropy 请求没有恢复，任意先验 UNKNOWN 保持原事实。`RECEIPT.json`、原 `execution_manifest.json` 与 `ROOT_RESULT_REVIEW.json` 支持这些结论；恢复后的自有 staging 清理只读取原 durable job，没有再次清理或运行科学。

## 完整原件与唯一共享归档

本目录是四消费者的唯一共享证据位置，不复制第二份完整共同 archive。`colab_validation/science_bundle.tar.gz` 的 SHA256 为 `be41893978aace1df60c1896cf289a0563e0dbff09edd31fc6c5b0e3294328a9`，1177071 字节、446 成员：44 个数学输入、4 份执行合同、390 份科学文件和 8 份子进程 stdout/stderr。`ARCHIVE_MANIFEST.json` 逐件记录原字节大小及 SHA256。

四个完整 RESULT 均在 archive 的 `scientific_result/<panel>/RESULT.json`，panel 为 single_cell、rate、coupled、tree。前三份单独展开；约 9 MB 的 tree RESULT 完整留在原 archive，另展开 7 个小原件。`RESULT_LOCATIONS.json` 标明 SHA 与展开情况。全部 CHECKS/CALLS、案例、参考、候选与环境均留存；`SCIENTIFIC_SUMMARY.json` 是原值和计数索引，不代替完整 RESULT。

总 suite manifest SHA256 为 `ccd36e9762bc55d05b0a8122880522a6923d51f852ba85d8217b57df17422f1e`，根静审为 `e1f74ef1f521004f8d33844caa8b686bb3bd228aee43eebb448f05d89c412ac4`。这两份原件都直接保留。根另流式核验全部 446 成员，并逐项读过 56989 条原检查。

## 临时环境清空后的恢复

临时文件系统在环境恢复时清空，原科学文件已在 Library 持久保存。此次从原 `HCSN_Common_Core_Colab_56989_20270101.tar.gz`（SHA256 `d0f45e7dc817baec0449faa425bc8e3fb471ac902aa8b546639b6087921d2b59`）提取原件，再核原 archive、全部成员和完整检查。没有重新拼接或重跑科学结果。

旧 103 文件临时暂存的精确 manifest 没有恢复，本包因此具有新的准备版本和 manifest；不会冒充旧 `989da87…` 身份。原 69 文件耦合暂存和原始科学字节不变。`RECOVERY_PROVENANCE.json` 区分原始运行资料与新恢复观察；旧原始执行说明另原样保留为 `colab_validation/README_ZH.md`。

## 重放与范围

校验 archive 和成员后，在全新输出目录运行原 `colab_validation/common_core_colab_capsule_v1.py` 可创建新的独立运行。需要 Python、NumPy、SciPy、mpmath，必须真实记录新环境和 provider。wrapper 共用全局 deadline，超时回收当前自有进程组，未进入面板标 skipped，失败保留首个失败和完整前缀；没有自动重试。本地自行重放不能因 wrapper 原合同标签而声称 Colab 执行。

结果仅覆盖原固定有限面板，不构成全可表示域统一误差、精确 elapsed 算术、连续转移/抽样资格、owner/native 或真实任务收益。浮点概率尾差原样保留，没有裁剪或归一化。共享 archive 中的 tree 源是已执行的冻结证据；活动 tree 模块另按独立发布范围处理。
