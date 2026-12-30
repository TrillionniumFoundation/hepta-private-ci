# CI run 52496722335：云端精确源码与可恢复证据交接

本目录是 executor 原路径丢失后的云端交接。只收录仍可获得的实际字节；未创建 commit、tree 或更新 ref。原本地完整 README 写入失败，此文为新建简报。

## 可立即发布的源码

- 路径：`tools/hcsn/qualification_20261229/renewal_inputs_tests.py`
- Git blob：`d76246d095ec02678f9dde2c9d3e19da6de82a8a`
- SHA256：`cb916d583e2a9c4db70c56898c74b10e8feddea655f44b39a2e5fa04c0d0eb8e`
- 8763 bytes / 167 行；33 新增、16 删除，共 **49 changed lines**。
- 原源 SHA256：`db4991558d3a459bb521e3761c576eb22bc9e61e1fe16113f5eea04abdda67cf`。应用前核对该身份，避免覆盖并发改动。
- 基线 `1f512e1bb72564a37a508e0dd18b3516ef8dc5ef`；此前已核对四个 owned 路径直到 `c723cb5ca5a3332da5dcca52129198a59507875b` 无差异。
- 云端对候选字节重新计算的 SHA256 与离线前已测试候选一致。`SOURCE.patch` 也恢复为与离线前记录 SHA256 完全一致的 4236 bytes；不是新改动。

## 原运行与修复范围

[原 run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52496722335) 固定 head `a546cf02c065f827c64e78e4f67b74b3a77018a5`，attempt1，completed/failure，更新时间 2026-12-29T10:12:01Z。checkout、Python 设置及依赖安装成功；第5步输入回归是7 pass / 1 error；科学资格步骤 skipped，artifact 数为0。

[原 job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52496722335/job/162408115863) traceback 指向旧 `renewal_inputs_tests.py:131` 的 `git clone --shared --no-checkout`，exit128。原测试捕获了子进程 stderr 但未打印。修复只改变该测试的 Git fixture：保留 blob:none 的本地传输，并显式覆盖 shallow/promisor source；39完整输入及删 stochastic 后37输入拒绝均保留。workflow、生产 preflight、run_cpu 与科学门限未改。

离线前本地观察：原已展开工作树8/8；相同 a546、Git2.56.1、depth1/blob:none/sparse 布局复现7 pass / 1 error，直接 clone stderr 指向 lazy fetching disabled / missing promisor object；修后两种布局各8/8 exit0。**目前只有第一组原版执行的工具回执仍有精确记录；复现及两组修后 raw 文件未恢复。** 这些结果摘要不是新生成的原始测试证据，也不是 full8 科学资格通过。旧 CI 的失败保持失败；root 发布后的真实全工作流仍是 gate。

## 证据身份

- RUN.json、JOBS.json、ARTIFACTS.json、JOB.log：store 保留的原 GitHub 响应/解码日志原文，UTF-8字节未归一化。
- SOURCE.patch：按原源码变更恢复，SHA256 与离线前实际记录匹配。
- SOURCE_BEFORE.txt：固定1f512原源，SHA256 与原测试基线匹配。
- tool_receipts/*.json：对仍保留的真实工具返回对象作新的 JSON 序列化，保留其中原始 output 字符串；没有伪称恢复原 stdout.log / stderr.log / EXECUTION.json。
- SOURCE_FREEZE.cloud.json：此次新建的源码绑定；不冒充离线原 SOURCE_FREEZE.json。
- OBSERVED_STATUS.json：保留已报告结果及离线不可取清单；不是 raw 日志。
- EVIDENCE_MANIFEST.json：仅列实际创建的 blob；明确 bytes、SHA256、Git blob、行数和来源。行数按 LF 分隔记录计，末尾LF不增加空行；manifest不自包含。

原 BASELINE、POST_EXECUTION、DIAGNOSIS、SOURCE_FREEZE、完整页面HTML、attempt002/003/004所有 raw 文件均列为离线不可取；未从聊天文本重建日志。57科学文件不变是离线前已观察状态，其原核验文件未恢复。本轮云端交接未运行科学模型、训练、Rust或新测试，未修改旧1550结果。fmt及commit/ref发布由root执行。
