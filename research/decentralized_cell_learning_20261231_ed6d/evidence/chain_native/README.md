# Native Head V2：固定源码真实 Linux 执行

原 Native Head V2 全部 21 项 unittest：**21 passed、0 failed、0 skipped，exit 0**，包括原先缺失的三个 native 测试。测试和生产源码未修改；这是受控功能测试，不是独立用户收益或新模型训练实证。

## 固定源与环境

| 项目 | 值 |
| --- | --- |
| Chain wrapper/test | 264ee88493062598a507d50c68f8c590554a4cf8 |
| Chain tree | f5acb0d8dc4f8fe98b2e7f86eb4868d8ebbf6e04 |
| Hepta evaluator committed source | 9d03b7c178fcf250395dbb5757f7f0ed87511952 |
| Hepta tree | 82dffafa30c30d03b2311bfd0ec33ee707b23ef9 |
| ELF SHA-256 | 34c567a1e79e87cc663d99e2bfab505186861ccc3d8e67f6ab58f0cb2db91397 |
| Build manifest SHA-256 | d077801ea5c1a5fdd003e4fcb1ca3ac5c5dd793ccacc93e925397736b8d6c705 |
| 工具 | Linux x86_64、Python 3.14.4、Rust 1.96.0 |

Hepta main 没有此 evaluator，使用真实已提交学习分支。原 test admission fixture 的 Chain source_pair 保留 8ec1f0ed；实际 wrapper 264ee884 由 source-before.json 和前后七份源 hash 单独记录，fixture 不是生产 source attestation。

## 原执行与结果

在原固定仓库 scripts 目录：

```text
/usr/bin/python3 -B -m unittest -v test_dev_native_head_evaluation_v2
```

TRNM_NATIVE_HEAD_EVAL/TRNM_NATIVE_HEAD_BUILD_MANIFEST 指向实际 ELF/manifest。TRNM_NATIVE_V2_TEST_ARTIFACTS 指向新独占目录。run-native-v2.py 是原外层脚本，保留实际路径、前后来源检查和原日志。preflight.stdout 是项目 --dev PASS；preflight.stderr 为空。

tests.stderr 保存21项逐条结果和 unittest 1.922秒计时；execution-summary.json 的2.0476317680149805秒是外层 subprocess wall，不是训练速度。源字节前后相同，git status干净。

| native case | 结果 | next-use正确数 | 原归属CPU总和 |
| --- | --- | --- | --- |
| test_actual_noupdate_retains_parent_for_later_use | NoUpdate，保留parent | 0/1 | 133527000 ns |
| test_actual_retained_training_and_calibration_tampering_refuses | 正常Selection；training/calibration篡改重算inventory仍拒绝 | 恢复后1/1 | 143874000 ns |
| test_actual_three_cold_arms_and_complete_partition_readback | Selection；完整五分区读回 | 1/1 | 161104000 ns |

成本属于原 wait4 collector 的归属范围，不含训练、特征产生、GPU、网络、存储或全系统成本。三个case的头权重和标签为原手工控制fixture，没有执行学习拟合。

## 原件留存

18个传输原件共129425字节，TRANSFER_MANIFEST.json记录精确字节数和SHA-256。native-cases保存原admission与COMPLETION；artifact-inventory.json是原运行inventory；retention.json包含完整文件名单和留存边界。

完整原运行目录仍在ROG：

```text
/home/qian-qi/work/chain-decentral-native-ed6d/native-v2-run-001
```

原测试在TRNM_NATIVE_V2_TEST_ARTIFACTS非空时不注册TemporaryDirectory cleanup，三个native case各61文件均保留。原inventory有189条、5870770字节，不包括inventory自身。18个非native控制的临时目录已由原测试清理，保留其原逐条日志。

完整原件包仍在ROG：

```text
/home/qian-qi/work/chain-decentral-native-ed6d/native-v2-original-run-001.zip
bytes: 2066026
entries: 194
sha256: 326fa40807168faaee1d4aa309f307f25087fec0e486d34519a2f3cef4351b9f
```

包含实际ELF、源副本、请求、原wait4/进程身份、attempts/decision/next_use/COMPLETION及构建/外层执行材料。原协议绑定运行路径，保存ZIP不意味着移动到任意目录可直接读回。原位readback已由原测试完成。

Selection case故意改写外部training源，验证retained run/partitions保持冻结输入；tampering case恢复内部training/calibration/COMPLETION原字节后完成最终readback。

## 历史与边界

历史18 pass / 3 skipped保持原义，本次为真实后继。最初核SHA时detached HEAD的preflight按原规则拒绝；切回原feature分支才通过，未修改guard。审计报告保留这两个操作。

原authority flags全部保持false，包括production_activation、independent_user_evidence、training_lineage_verified、candidate_adoption_authorized、final_use_authorized、learning_reward_authorized、settlement_authorized、cost_completeness_verified。本次仅关闭“三项原native测试缺真实执行”的局部blocker。

## 建议发布位置

本目录小文件追加到既有V2分支的：

```text
docs/development/evidence/native-head-partition-v2-20261231-ed6d/
```

完整ZIP可同目录保存，或作为原件release资产，并在该目录附发布位置；archive.json中的原ROG路径和摘要保持原义。不得把delivery后继提交冒充原实际受测264ee884。

