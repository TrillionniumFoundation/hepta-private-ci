# 原云任务身份的实际状态更新

2026-12-08 10:28（America/New_York，UTC−05）的实际只读观察。
这是 `GN_DIRECTION_PROTECTION_PROTOCOL.zh-CN.md` 封存后收到的资源
状态，不改变该协议的任何数值算法、数组、预算、方向或执行授权。

## 原身份与观察结果

| 资源 | 同一原身份 | 本次原 CLI 返回 | 结论边界 |
| --- | --- | --- | --- |
| Colab | `hc-de67954247bdbee4daabba76bb5bb61c7d57fd5b` | returncode 0；`ALLOCATION_NOT_OBSERVED_NO_RESUBMIT`；phase=`allocation_unknown`；runtime_submit_attempts=1、kernel_submit_attempts=0；owned_runtime=false、owned_kernel=false | allocation 仍 UNKNOWN；没有获得运行权或重新提交许可。 |
| Kaggle | `hc-142fb3fa5a56eb613c2d59e03fde83359a64ee1a` | returncode 1；HTTP 403、PERMISSION_DENIED、`kernels.get`；rpc_action=get；remote_effect_unknown=false | 当前原任务状态读取被拒；这个 GET 的已知无远端效果不消除旧任务的历史未知。 |

两条原 CLI 分别耗时 20.512370387s / 16.368919187s，并发观察整体到
回执前 20.520252434s。Colab UTC 15:28:40.361615；Kaggle UTC
15:28:36.218309。没有新 allocation、kernel、账号轮换或 release。
原命令、回码、全部字段在下面的完整公开原件中，不用这次状态把旧
执行/成本 UNKNOWN 改写为零。

## 工具传输与精确回读

较早的同 key H 调用及一次 inventory 查询均 MCP timeout，原记录
保持不变。经 root 明确授权，使用保存的同一 executable/argv/key
执行工具定义的 exact retry reconciliation，得到原 key 的 durable
job `1a256451709-e37d-1cd03`，request digest
`712cf81eaf0e618ed7c292298ebb0c1dffbe61a2a4f666ee40bdcc529a0d4cdf`。
返回 `reused=false`、launch=launched、audit_recorded=true；这只说明
本次被观察为该身份的 durable 启动，不能追认先前 timeout 没有执行。
随后只读这个 job，终态 succeeded、exit0、output_complete/output_durable
为 true；stdout 3326 B、stderr 0 B。

`cloud_observation_after_gn_v1/` 保存了工具原 text block 的精确 UTF-8
字节，不通过 JS 数字重编码改变原整数 fingerprint：

| 完整原件 | bytes | SHA-256 |
| --- | ---: | --- |
| START.block0.json | 5,385 | 902ecc3db14916cac2143b1861b244877e639dde6ff62fdb25fe025a278a9525 |
| STATUS.block0.json | 732 | 9ab6eb630306b8a908cadfdb7abffdb3e316052222008b93af321461688c26c4 |
| READ.block0.json | 10,565 | 0d7bb5313838f32988abfb498ca8883b931ef06aa26ea790c02ba1fc4dcd5fee |
| stdout | 3,326 | 98f4cbce7c5bd54683a1e01e07c8f29d05176b0025cbd72e95cda1d67683d7bb |
| PUBLIC_RECEIPT.json | 4,120 | 2866bb9612e7ad71f5ab114ef541ba0774693ec31ba1bf1ef3baabf78e82f981 |

两份完整 provider stdout 保留在原 ROG 私有目录
`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/resource_status_after_gn_20261208_v1/`，
没有复制账户邮箱到公开结果。Colab 932 B，SHA
`0b9017f266048d4493b029ee1ba08cd514f35d7f80ad0e1161e82f82b8d697d8`；
Kaggle 275 B，SHA
`97244aefcb7e9af344eb1aecf10efb1d2f6b9c759a160f69cacbcbb6cf4d1070`。
两份 stderr 为空。公开原回执由完整 CLI JSON 的固定字段白名单生成。

## 本地持久化中断与已核恢复

第一次保存工具回读时，创建本地结果目录即报 ENOSPC，未写出文件，
没有重新调用 provider。随后仅迁移本线自己拥有的工作树：2837 项、
48,240,464 个普通文件字节逐项 SHA/模式核验，原绝对路径保留 symlink；
共同 Git 目录没有移动。已核冗余副本删除后，保存的是同一批已收到的
原工具字节，未重新查询云任务。

完整迁移索引 844,527 B，SHA
`56ecb8927acdc278d11cde8011b81163ed425397b4a22d691dda8ae282a6d5a8`，
与完成回执一起归档。两份未提交数值源码原字节同样保全。
本地原件保存与回读耗时 0.000766731s（到 receipt 前）；迁移工作独立
记为 1.876827408s，不混成模型计算成本。

数学诊断仍未启动。后续需使用实际可用资源并守原唯一执行身份，
不能因这次观察成功把 Colab UNKNOWN 当可重提或把 Kaggle 403 绕过。
