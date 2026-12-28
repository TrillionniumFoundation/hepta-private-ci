# 环境封装修复独立静态审阅

结论：未发现阻止这次封装修复发布的具体控制或预算错误。仅读源码，没有运行安装、模型或第三面板。

审阅 cloud_runner.py SHA256 4614907777f79eb2fd96736d5f942bd03c9d6443780aba360d0818650486a3ac；前版 f01264133c5c38e7d3b24bc987202190876c89907b995798852d2252d9851f83。已逐段比较差异，并额外阅读 command/download 的完整剩余预算与异常处理逻辑。

- venv 使用 --without-pip；官方 pip 25.3 zipapp 同时固定来源、1721080 字节和 SHA256 e6f15b8635aae29aa2aa3d5c0e5b19d8998f8012664ce091d79ef2ef0d6b25e9。
- 子 Python 使用 -I/-B，pip 使用 --isolated，关闭自动重试，只允许二进制 wheel。安装前检查 prefix、base_prefix、用户站点和 system-site-packages；安装后检查五个既有版本以及实际导入文件位于隔离环境内。
- 预检和隔离回执纳入最终保留。各命令仍受 min(阶段上限, 剩余工作时间) 约束；原 600 秒总限额、560 秒工作预算、40 秒最终收集预留保持。
- 科学源第 26 次发布、FREEZE、候选、模型、面板与科学门未改。新封装应使用新的冻结执行身份，不重放已终结的首次失败。

首次 Colab ensurepip 失败及 actual_process_launches=0、third_blob_download_attempts=0 继续保留。ROG Python 3.14.4 的小型准备检查只支持该环境中的测试结论，不能替代冻结 Colab Python 3.13 实际执行。最终平台状态与科学成功仍须分别报告。
