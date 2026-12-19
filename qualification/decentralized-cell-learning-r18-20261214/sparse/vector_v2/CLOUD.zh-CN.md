# R18 v2 Direct 云端执行与回收

这次完整路径对照已结束并回收，数值全部一致，两个目标批宽均未形成整体提速。
解释与全部配对比值见 [总报告](../README.zh-CN.md)。这是 R18 的新算法对照，不是
旧未知 Kaggle 请求的重播；没有变更账号、权限、生产开关或旧冻结源码。

## 原请求和状态

| 项目 | 原值 |
| --- | --- |
| Provider / account | Colab / tomas |
| Request ID | cell-r18-sparse-direct-colab-tomas-f14e-20261214-v2 |
| Provider ID | hc-f444f9b6231c1c34aa374ea1cd47a77f3c92e7b4 |
| Adapter job | eaab0db1-045e-49e7-87ea-697e5b70c355 |
| Endpoint | m-s-usc1b6-2ldf4p90yo302 |
| Kernel | 0946c2f0-ce61-48ea-958c-3f8dbd47eb29 |
| 配置 | CPU，provider 600 秒上限，原子任务 550 秒上限 |
| 最终状态 | COLLECTED；compute_succeeded=true；release.phase=released |

原计划在 2026-12-14 09:08:00 UTC 建立，执行阶段只提交一次，09:15:44 观察到
REMOTE_TERMINAL succeeded；09:17:29 完成校验回收和资源释放。过程中一次 inspect
明确返回 ACCOUNT_OR_REQUEST_BUSY，保留原观察并等待原控制进程，没有重发 execute。
provider/执行/收集记录均在 [cloud_history](cloud_history/collect_v2.json)，原始回执
和权威 H 进程状态也保留。这里的 UTC 仅是机器审计时间。

## 源码身份和完整输入

| 对象 | 字节 | SHA256 |
| --- | ---: | --- |
| 40 成员原离线 ZIP | 319158 | b1ddd2f13a69aa8721ca901aa0ac42b2302e62097d89430d738b5bc6e8c588da |
| 原实验入口 | 429390 | 69bb20741f87431d9ee9ddd9f8334dcd83ca9555eb8dd8f892d92934806cebe0 |
| 实际提交的运输入口 | 259488 | 46dc8f18671a1ab91273bdc1ec51da09fd253703f8a99d8ad7e348a0789c1698 |
| 回收的原结果 ZIP | 213313 | 5a6ccafa8dd7a9248af79d875b1b098517109016dc082e949d0884663fdc8ea0 |
| 原实验 results.json | — | f691692e4a71b65063b1043cac8781c9037e0ead9bd187dae569ad846c7557b4 |

v1 plan 因原入口超过 262144 字节明确拒绝，失败记录保留在
[plan_v1_source_limit.json](cloud_history/plan_v1_source_limit.json)。v2 通过 R17 原样的
嵌套 ZIP 运输器恢复全部原字节，含 22 个 NPZ 内成员，共校验 62 个成员。没有丢弃
暂未使用的 manifest 输入。构建环境 zlib 1.3.2、Colab zlib 1.3；实际恢复的压缩流
仍逐项通过原 SHA，未为版本差异放宽要求。解码器的旧 R17 schema 名表示复用协议，
完整输入/入口 SHA 与新 R18 请求 ID 才绑定这次执行。

本地 [verify-only 原件](cloud_package_v2/local_verify/transport_receipt.json) 明确没有
执行实验；云 [运输原件](colab_v2/original/transport_receipt.json) 明确已执行并完成。
[执行原件](colab_v2/original/sparse_direct_execution.json) 记录 12 次及 exit 0。
[完整原 ZIP](colab_v2/original/sparse_direct_artifacts.zip) 与解包目录逐字节对应，
[回读记录](colab_v2/RETRIEVAL.json) 保留固定远端文件版本及四块传输 SHA。

## 独立结果检查

[检查器](analyze_direct.py) 在观察云数值前按
[ANALYSIS_FREEZE.json](ANALYSIS_FREEZE.json) 冻结，SHA 为
a1de736bdfb7a81aa5b9d723550e30ef6549c2d062307ace44978dbc20ec0b55。
它检查完整随机运行顺序、12 个 run、36 个数组的成员/类型/形状/全部元素、原归档
及数组 hash、每个拒绝 ID、88 个边界计数、无重复 fallback、各时钟分项，并独立
重算所有中位数与配对比值。没有挑选第三次较快的 width 256 核心运行。

[INDEPENDENT_ANALYSIS.json](colab_v2/INDEPENDENT_ANALYSIS.json) 的 SHA 为
239c661631bcba94abe0408c166f19bc00d40c9182e6860a0703e613b2a326da。
该核验不增加新用户样本、模型效用或 BP 对照，也不证明所有硬件都会出现相同比值。

## 可复现入口

在 R18 根目录先按 [输入准备](../../INPUT_LAYOUT.zh-CN.md) 建立离线目录。运行
原 Direct runner 或独立分析的例子如下，输出必须是新路径：

```bash
python sparse/vector_v2/direct_compare.py \
  --fast /tmp/hepta-r18-inputs/fast --direct /tmp/hepta-r18-inputs/direct \
  --output /tmp/hepta-r18-direct-new
python sparse/vector_v2/analyze_direct.py \
  --inputs /tmp/hepta-r18-inputs \
  --results sparse/vector_v2/colab_v2/extracted/experiment \
  --output /tmp/hepta-r18-colab-independent-new.json
python sparse/vector_v2/build_lossless_transport.py \
  --transport ../decentralized-cell-learning-r17-20261214/transport \
  --package sparse/vector_v2/cloud_package_v1 \
  --output /tmp/hepta-r18-transport-new
```

运输构建器使用本包保留的原 ZIP/入口；完整字节身份不符就拒绝。用于从离线输入
重新生成包的 build_direct_cloud.py 则接受固定 R17/cloud/build_cloud_fast.py 模板；
不同 zlib 若产生不同压缩字节，新的包不能冒用本次固定运输身份。原 Direct 的本地
复现只依赖原文件身份，不需要运输重打包。实际云运行使用新的请求 ID，不复用这次
已经终结并释放资源的请求。
