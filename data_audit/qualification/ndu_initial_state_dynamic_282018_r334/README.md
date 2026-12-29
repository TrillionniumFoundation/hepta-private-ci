# 动态 InitialState NDU：完整原始执行记录

本次固定有限图资格结果已执行并由 Root 接收。源码入口和结果说明见 [模块 README](../../../tools/hcsn/ndu_initial_state_20261228/README.md)。

## 原任务

- Host/job：rog / 1a2c059651b-49c7-12364。
- Request digest：1425d02b6670e9e8a77231d58fa74bf74edf56f856ffcde5592b659ab409a772。
- Fingerprint：字符串 1451795339717700072，保留完整整数身份。
- H exit 0；输出 complete/durable；stdout 20,276 B、stderr 0 B，均接收至 EOF；无自动重试、取消或超时。
- 实际 6 个 fresh 初始化、6 次原 costs forward、4 次 backward，134 项检查通过。
- Jπ 29 个梯度与 S 27 个梯度及两项 actor 缺席均完成对照；最大绝对差分别为 2.7755575615628914e-17。
- 固定 1/1024 候选步实际增益 0.00046966167222489696；这是固定合成特征上的观察。
- 原 wrapper 耗时约 1.6401 秒，科学入口记录约 0.5312 秒。这些不是用户要求持续研究的总时长。

## 文件及身份

RESULT.original.json 是完整原始结果的逐字副本：676,254 B，SHA256 c7343793107e20ba3d03b2f4639d59d234a80463cd53fe0e67532de02e9a90bd。全部 11 个固定版本页及前后 file_info 保存在执行封装中。

ACTUAL_ENVELOPE.json、SOURCE_ENVELOPE.json、REQUEST_ENVELOPE.json 分别把完整原执行包、源包、派发前请求包保存在 original_utf8 字段。解析此字段即可逐字恢复其原文；各自 original_bytes/original_sha256 核验的是恢复后的原字节。封装 JSON 自身与其内部原件是两个不同文件身份。

原执行包：cb8034f4a9827d9e9501b7827025caf65f8491bf，1,770,186 B／824b12359e8585cfb7e49f7dfee368aea7cb1149ade423a45cb120714f53800f。
原源包：7b0c620a444c8ed680194b34ebe0953141196362，335,235 B／375778d62b1d38a74c3b74176bb5d0058f0045f0af7003e11fd75e1703550aae。
原请求包：646714c442ff2afd420c419e6bff3420e318a2f6，139,344 B／5e42f4d915b83b29c224c0bc7b8bf23e5be1128fd1989e894716d4a52e5f00f3。

RUN_WRAPPER.py 是实际派发的 118,800 B 脚本，SHA256 79eff116c1ebcbb33817dd2944d1152c97a966c336553c772701838d16a9cb8f。它以新的独占目录物化 11 个项目模块，并在入口前后核对实际导入路径、13 个来源／输入文件、已资格环境报告及 4 个 NumPy/Torch 文件。全部原始内容、版本、stdout/stderr 与 142 项 Root 保存数据检查均保留。

## 接纳范围

资格覆盖固定有限图的动态 NDU 信用接合、一次真实候选步、原绑定变化拒绝和有限失败前缀保留。独立标量 oracle 仍使用同一神经 body/autograd；保存的梯度是形状、摘要和比较统计，并非所有原始坐标。

数据是合成四维特征；没有自然媒体质量、完整条件律、连续极限、原生 200M 账户或全部共享库闭包的资格结论。声明的环境比较仅覆盖具体所列原件。后续 peer 审阅若有补充，会另行追加保存，不替换本次原始结果。
