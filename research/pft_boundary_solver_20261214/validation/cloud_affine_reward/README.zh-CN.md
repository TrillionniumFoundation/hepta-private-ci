# 首轮真实 Colab CPU 资格验证

2026-12-14，冻结协议和源码之后，经 HeptaRuntime 的 ROG `hepta-compute` 入口实际提交 Colab CPU。科学 request 为 `pft-affine-reward-cpu-20261214-27970-v1`；provider adapter job 为 `e6a1a51c-3298-45ee-a080-7d87021d0042`。原请求依次完成 `PLANNED → REMOTE_TERMINAL → COLLECTED`，provider 终态 `succeeded`、`compute_succeeded=true`，收集后记录 `artifacts_verified_and_retained` 与 `complete_and_resources_reconciled`。

## 冻结身份与原始记录

- 外层源码 `combined_cloud_task.py`：100,319 bytes，SHA256 `552c5d043fe1c1660a6b400e0b6ee3e6293b72200e437ba956bd5d7bc25fdaab`。
- Affine worker：37,153 bytes，SHA256 `fe2bc78fbee4834c350a898383aff0b5d96764e921e252ac3db632b1125d7372`。
- Reward worker：35,213 bytes，SHA256 `ad6bc287faff0b8211118c6ff5913bff8b91c49ce274beee82d5ce87e7c969a4`。
- 回收 `cloud_results.zip`：83,054 bytes，SHA256 `823e3d9ff2176429623111938ede97f8e3ec77ba21d6a96470301a8b039b6028`。

`collected-artifact-receipt.json` 保存 provider/router 返回的 artifact 目录、SHA、大小与完整日志标记。下载ZIP时固定第一块版本读第二块，拼接后重新检查整个SHA。`ARTIFACT_VERIFICATION.json` 记录24个内部文件逐一核对大小/SHA、两个worker及外层source身份。`extracted/` 保留原始来源、协议、数据、stdout和stderr；不是后改写的汇总数据。

## 结果

| 验证组 | 云上实际检查 | 结果 |
|---|---|---|
| Affine transport | 24个目标、96种分片；792种moment顺序、1,584种endpoint顺序、1,440个局部预测；13项合同拒绝 | 精确有理数的最大endpoint权重差为0；错误正则变换、重复prior、直接平均参数及非线性丢信息的反例保留 |
| Reward/tangent uniformization | 86个binary64问题、18个70位高精度问题、4个sharpness反例/等式、5项无效计划 | 所有声明criteria为true；finite fine-case最大reward误差2.3936674864444285e-10，reward-direction误差1.4052203844983069e-11 |

两位原作者另行审查云结果。`AFFINE_CLOUD_REVIEW.json` 核对冻结源/协议原字节，并确认除execution外所有数学字段与本地结果相同；`REWARD_CLOUD_REVIEW.json` 独立从原始case记录重算门限和hash。浮点比较采用预先声明的margin，该margin不是严格舍入误差证明；初次本地高精度比较的开发失败保留在原理论资料中，没有通过云后放宽协议。

## 环境与时间分母

Colab报告 Python3.13.18、Linux6.6.159、NumPy2.4.6、SciPy1.16.3、mpmath1.3.0。两worker在独立工作目录的两个子进程中并发执行，环境线程数设为1。外层墙钟8.645620218 s；affine子任务含启动8.615709452 s，reward子任务含启动4.199390380 s。affine内部计算墙钟8.339353214 s，reward验证核心1.182685569 s。

控制与执行命令另有分母：plan22.863 s；有效execute86.635 s；inspect9.322 s；collect29.808 s。它们不能被包装成训练加速比。ROG上的Rust源码测试属于另一环境，未声称本Colab任务编译或运行Rust。

## 保留的失败与边界

第一次execute调用误带该子命令不支持的`--json`，argparse以2退出且没有dispatch。保留了原错误和回执；纠正argv后使用同一个科学request，而非创建替代request。后续只读页面/文件读取的临时传输错误通过原路径与版本再次读取，没有重启计算。

本轮实际验证的是有限、冻结的数学算法和数值约束。它没有运行LLM训练，没有恢复全模型权重，没有证明任意encoder之间存在可逆仿射映射，没有证明网络参与者独立、数据隐私或训练收益，没有替换生产checkpoint。新CPU任务成功也不消除审计中保留的旧403、429、MAY_HAVE_BEEN_SENT及其他unknown请求。

第二轮全局多子步尾界属于不同的新增数学协议，另有source/request/结果目录；首轮86例不能替它提供完成证据。
