# Omni 完整骨干尝试：实际失败与来源诊断

本包保存 provider job `17a00658-82b6-4da5-8026-fe33a81af239` 的实际失败投影。正常控制 wrapper 的 H 作业 `1a2a43469ad-d253-14f20` 返回 0；provider 实际执行返回 1、状态 failed，云执行已停止且进程组不再存活。两者含义必须分开。

## 首个确定失败

固定源 `a10a55064b6d37ef92f18e2956ec3f0d1670b9f1` / freeze `a75ed3317ec21f4d03d8f31cac08f089f42c5b408b0843e2259d6fb0dfc60ce4` 在 imports 闭包阶段处理 `_nx_cugraph._version`。其实际 owner 为 `nx-cugraph-cu13==26.6.0`，原选择器因 `one_exact_official_wheel_no_trial_fallback` 拒绝。尚未完成 imports 观察、原生 ABI 资格、checkpoint 装载和四请求文本执行。

独立后续官方来源读取证明：该精确版本的 PyPI JSON 只有 wheel-stub sdist；其 pyproject 明确使用 NVIDIA 官方索引，真正的 153298 B wheel 位于该索引。完整 wheel SHA、WHEEL、RECORD 与版本源字节均已保存，无安装、无包导入、无模型执行。它支持一个严格新来源候选，不证明旧现场文件已与该 wheel 全部匹配；现场被拒分发的 WHEEL tags 没有保存，未来仍须检查。

## 已完成与未完成

- Bootstrap 的 8 项公开资产准备 passed，首末身份相同，launcher 确实尝试执行。
- 先前 Google namespace 修复已实际匹配固定官方 `google/__init__.py` 774 B；这只覆盖该成员，不覆盖整个 google-colab 分发。
- 原始计数保留：frontend_calls=0、neural_calls_before_ready=0、weight_files_written=0、optimizer_updates=0；summary 的 actual_requests 和 actual_backbone_forwards 仍为 null，不补成 0。
- 原导入快照含 10027 个模块名。到失败时记录 70 个已准入分发、119 次官方 HTTP 请求、2556277209 B wire；剩余已加载成员仍需原门完整检查。不能把名称清单等同 owner 身份验证。
- 同快照含 TensorFlow、JAX、Keras 等路径。PyTorch-only 启动方案仍为独立源码调查，不在本次失败中追溯生效。

## 时间、成本与原件

Bootstrap 记录 3.26054779399999 s，worker 到失败记录 179.94013551399996 s，包含归档的外层记录 206.722877036 s。这些是各自记录窗口，不是整个账号分配的费用或端到端生成耗时。未将失败初始化费用删除，也未推定模型运行成本。

三件正常 fetch 原件分别通过预定 SHA；完整 archive 为 3497280 B、234 个普通成员、25051359 B 展开字节。所有成员身份已核，完整原件保留 ROG，本公开包不重复压缩或发布私有大包。索引记录原科学 RESULT、导入清单及新来源审读的精确身份。

元数据辅助作业的失败/未知也保留：首次 inspection 因 atime 比较失误返回 1，后继稳定字段检查实际 0；来源说明辅助脚本因缺少 metadata 键返回 1，后继只读说明保留缺失值；H1508a 的 projection helper 为 launch_unknown、没有权威终态，未重启。它们均不是云科学首错，不覆盖或改变原失败。

## 交付范围

本包为已保存结果的派生投影。endpoint、session、launch nonce 等私有字段不公开；原 summary 原 schema、原 null、原否定结论保留。没有新 submit/run、没有 replay、没有四模态完成或真实音频输出声明。
