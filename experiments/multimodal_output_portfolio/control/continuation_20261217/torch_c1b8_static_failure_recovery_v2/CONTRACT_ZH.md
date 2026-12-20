# 恢复范围与身份合同

本目录仅恢复原 c1b8 静态定位论证与元数据复算。原只读诊断源码、PROCESS、H 请求/状态/read 记录、OBSERVATION/ROOT_NORMAL 由 ROOT 恢复，本目录不覆盖它们、不创建远程任务。

下列旧本地指纹是恢复前历史，不是已存在的 Git 证据；一次远端读取均返回 404：

| 旧文件 | B | 旧 Git blob |
|---|---:|---|
| CONTRACT_ZH.md | 3967 | 9ab6d6cb1d7b1e64311482d37403f0af1abf11de |
| count_progress_metadata.py | 7561 | 2b441f98c8883fee5969966345b07af2b0a8f4dd |
| COUNT_PROGRESS.json | 10302 | 0de20de2e98bdb3687d2852e1aaea23af523a510 |
| FAILURE_STATIC_REVIEW_ZH.md | 6549 | e499cc300fad4d27912d1cccde025a7ce37a37f0 |
| DELIVERY.json | 2215 | 21ac7aac3e57cadc75dae0d1220f2bd212bb5348 |

恢复版采用新 schema 和新指纹，不伪造旧内容、不把新元数据当原观察。唯一运行的本地程序 count_progress_metadata.py 验证原 STAGE_PROCESS、失败 stdout、carrier receipt、压缩/展开流、21 个载荷的完整字节身份，读取 ZIP 中 JSON，执行对象键计数和整数加法。它不执行科学源码、不构造 Torch 张量、不求 NDU、不重放候选。

原 STAGE_PROCESS 为 1,056,551 B / SHA256 fbedfd33f6ae2cf28198588a55fe829852087e824cfedd0d4b2fae0789182484 / Git d2fb9b9704dcf6d51477cf7ab57d518b3e1eb54a。原训练 ZIP 为 670,503 B / SHA256 74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d。ZIP 读取仅恢复元数据。

COUNT_PROGRESS.json 保存完整输入身份与逐段 ledger。“未到达”限定于计数入口，“不确定”区间完整保留。后续当前资源诊断、import-only 诊断和 actual T 的 stage/science 状态必须分别记录，不能用一个实验替代另一个实验。
