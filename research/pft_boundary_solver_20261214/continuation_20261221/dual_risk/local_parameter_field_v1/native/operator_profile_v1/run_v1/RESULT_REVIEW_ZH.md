# Operator profile v1：科学同值，计时采集失败

## 结论

此次唯一复播按冻结提交 `6f2d4f50121334659dd5a2ebfbc78f61d3e0fe7c` 执行。原科学驱动完成，全部科学门通过；11 个 NPZ 中 130 个数组逐字节相同，另 28 项结果投影、模型计数及 field 行数检查全部相同。

**本轮 profiling 失败。** `sys.setprofile` 在模型加载期间的导入链上收到第 5,000,001 个事件，超过事先冻结的 5,000,000 上限。观察器随即停用；科学驱动继续执行，未替换函数、未安装模型 hook。科学同值只验证此次观测没有改变科学输出，不能把失败的计时采集记为成功。

## 保存结果与成本

| 项目 | 本轮实际值 |
|---|---:|
| 平台退出码 / 超时 | 1 / false |
| worker completed / all_checks_passed | true / false |
| science completed / all_scientific_checks | true / true |
| observer complete / events | false / 5,000,001 |
| worker wall / CPU | 10.142995656 / 11.410807805 s |
| supervisor wall | 10.782599632 s |
| worker peak RSS | 578,628 KiB |
| 原科学驱动 wall / CPU | 10.018026315 / 11.139715854 s |
| backbone / head 次数 | 118 / 118 |
| prompts / input tokens | 403 / 53,168 |
| field 次数 / 行数 | 40 / 370 |
| 新未见数据 / 拟合 / native 构建 | 0 / 0 / 0 |
| 科学启动 / 自动重试 | 1 / 0 |

`PROFILE.json` 仅保留了两次加载前 NPZ 保存和一个尚未返回的 `load_model`。没有 backbone、head、field 的完整区间。callback 自身累计约 4.757 s，既不等于完整观察开销，也不能从受扰动 wall 中扣除得到自然运行时间。本轮不能提供组件比例、训练加速或 v1 与其他实现的可靠速度比较。原驱动自带 field 计时仍保留，但不替代所缺的分解。

实际运行在既有 ROG CPU 环境，未新开 Colab/Kaggle；没有服务账单证据，货币费用记未知。原 H 任务身份、退出状态及超时合同保存在 `PROCESS_RECEIPT.json`；原始平台日志保留于任务服务。先前机制 v1 的 C 事件配对失败、诊断和机制 v2 的 4/4 检查也全部保留，不与这次实际失败混合。

## 证据身份与下一步

- supervisor RESULTS：`cd2fac10e00ac4573e42e5acb1a8d75b6154a3335567ef0232ff4719db311f53`。
- WORKER_RESULTS：`7c2354465678774531db934d52b63fd69417cc1ceddea98686ce0d95e199dc39`。
- PROFILE：`49c4bba3b712d8fa4ec66b2d1ebc3aef877e92156343a32e9d6e530b9763a061`。
- 原样保留的 actual RESULTS：`4d86217e9b421ef94352e6de5cc650449cd2ca0a7c175b1607733d045519fe1e`。

本地 12 个与既有参考产物 SHA 完全相同的文件采用已核对字节的本地复制，变化的 actual RESULTS 经只读压缩传输后核对完整 SHA；具体来源保存在 `LOCAL_TRANSFER_PROVENANCE.json`。ROG 原始产物未改写。

后续 v2 将只给 `load_model` 的代码对象设置入口/正常返回边界事件，加载内部没有全局 profile callback；返回后才开始固定科学区间的观察。v2 必须另行检查、审阅、发布和授权，不提高本轮上限或重放本轮身份。
