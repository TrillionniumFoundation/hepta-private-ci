# keep_at / omit_at 四核独立限定审阅

## 结论与准确范围

本次未发现四个新核心在预定正常路径、计费差量或奖励区间方向上的确定阻断。此结论是源码与符号审阅，不是实际模型运行通过。没有执行 Python、AST、import、模型、资格、exp/log、LP、H 或宿主操作；没有修改候选、旧结果或 Git ref。唯一会话计算是 JSON/字节核对、精确 patch 重构和审阅者另写的固定整数费用加法。

审阅的固定入口为 DELIVERY_INDEX 250272b8034c477b5e1f1092836dc4b10841b15c，SOURCE_MANIFEST 8e000d6d7f8711c05c2c21dec7228d2dabf13d64。四核共 785 行：at_profile_control.py 97、single_path_generate.py 171、at_profile_study.py 344、at_profile_reward.py 173。14 个交付 payload、其 manifest/index 与 14 个必要父源/依赖，共 30 对象 251550 B，首末均完整 fetch 并核 bytes/SHA 相等。全部身份见 READ_IDENTITIES.json。

新旧 generator 的 5 hunks 已无模糊正反重构：+22 / −6。父 a5ef311c7052799e3eab4f40e8d53ebe7cb82589（9288 B / f58ac7ba96e7087a3ab7213fd95d853690993900a8c963f3edd686f8c122cdbc）；新 02f28a6b70fc1592ab29cbd1d8d0f69ebfafa4f5（10239 B / 1e5f1a7f780dcd199e8b181937c74e1579726814bc5d9290d003ba60e5750df5）；patch 1b7c7637b72839a2c9cb13ad1c00d6c488798b4a。精确 hunk 位置和费用复算保存在 STATIC_CHECKS.json。

本报告不替代 runtime_hia 对最终 outer、请求、Epoch、输出和晚期收尾的审阅。作者已报告原 outer output 路径被预算对象覆盖的 F1，另有 metadata-only FIX01 f6e113bed42e2cc4e2ecdb1b1e3902314df8f27d、替代索引 2277c63817d0cc3d64e3a2b17c28593ef1873d33；据作者说明四核和全部 Python 不变。本轮没有重新审核该完整替代 outer，也不把旧 b723b95b 包记为已修后可执行。

## 1. 实际控制与默认路径

定位：at_profile_control.begin L20–38、choose L41–83、finish L91–97；single_path_generate.generate L15–33、L103–128、L149–171。

