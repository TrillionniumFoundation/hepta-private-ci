# Root：12 个独立补丁的 Actions 一次准入

原始准备 tree 为 `26308d1084ab278a6fc5eedb0c6a3e6d10ecefd5`，33 文件、380,716 B。Root 已全文审阅新增 13 件材料，并完成 85 项静态身份核对；原 R1 的 16 件科学源与其 Git tree 一一相同。

## 本次执行的具体目标

在新的 GitHub Actions provider 上检验原来的 12 个独立 rank-one Cell patch，保留 88 forward / 1,136 positions 上限、完整 50,304 词表、margin≥1、保持容差≤1/5000、argmax、真实递归 EOS 与 76 字段恢复门。软件字典、三类源码身份与 aliases 不改；全部模型计算仍由原 outer/driver 负责。旧 Colab、Kaggle和 H 状态不作新的终态推断。

## 已审阅的执行边界

最多七个直接子进程，全部由新 owner 收割；原 outer 另外拥有自己的科学 child。无柄启动、超时、晚终态、恢复失败、缺少完整原件都不作成功。收到正常科学负面可以完整收取，并如实记录负面。供应 A/B 和离线安装另计，原科学 600 秒、一核、8 GiB AS 以及原子进程 CPU/时间门保持。

GitHub setup-python 是固定官方版本，但仍可能使用 toolcache、内部重试和未做 release digest 比较的下载流程。Root 已从固定官方源码和 release/manifest 元数据核实这些行为；本轮没有下载那份 Python 大包，也没有声称与旧 Colab ELF 相同。实际 executable before/after 和原完整软件门仍必须通过。

主科学产物和小回执合计仍限 32 MiB。额外准入一份供应 A 失败时的下载前缀，最多 200 MiB，独立归档；不挪用或提高科学预算。真实上传终态、完整下载和全部归档成员核验尚待执行后完成。

## 本次发布差异

活跃 `ADMISSION.json` 绑定 fresh 父提交并准入一次，正式 workflow 同步其 SHA。原准备期 disabled admission 保留为 `PREPARED_ADMISSION.json`，原准备 workflow 和 SOURCE_ONLY 文件继续作为执行前历史记录保存。源码和 source freeze 不变。Root 不依赖定时任务，不设置自动重跑。

本文件记录一次具体研究实验的准入，不提前写科学通过，也不替代真实生产 owner、HIA 全词表接线或跨机器效益验证。原 64 输入已经暴露，不能用其结果声称分布外总体保持率。
