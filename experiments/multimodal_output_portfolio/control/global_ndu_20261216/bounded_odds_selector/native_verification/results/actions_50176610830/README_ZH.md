# 原 HIA 原生门在加载环境准入前停止

固定 source 1fd35c517ef28e25cf63909b7e6ab4fe836d2052，run 50176610830 / job 154738275159 / attempt 1。实际 2026-12-17 23:00 UTC 完成，结论 failure。

原 format_receipt.json 与 run_01/runner_receipt.json 从原 job 的 BEGIN/CHUNK/END 日志逐字节恢复；两端元数据相同、连续 chunk 编号、完整 bytes/SHA256/Git blob 均验证。共 4853 字节。其余三个预期科学输出在日志中明确 missing，不存在的文件未补造。

实际 just 1.51.0 fmt --base c85957819d29c603f648b896ab8315a0bb8a03f1 及 git diff 成功，覆盖该次 1fd35c51 源；后续 TTT 源不在这个 checkout。format 完整 .607230014 秒。

父 runner 用时 .066609099 秒，CPU .039958 秒、峰值 RSS 20824064 字节；child_launches=0。configure 拒绝非空 LD_LIBRARY_PATH，原 Actions setup-python 注入 /opt/hostedtoolcache/Python/3.12.16/x64/lib。该拒绝在原生子进程创建之前，尚无 assembler/native/VM/oracle/ctypes 结果，也没有训练。资源限额未被击穿，不解释为模型或 HIA 数值错误。

修复方向是新 workflow 的 native step 显式清空继承的 LD_LIBRARY_PATH 与 LD_PRELOAD，然后仍由原 configure 检查为空；保持原 60 秒、20/21 CPU、256 MiB AS、单核、830 native + 830 VM 和原源 pin。不能删除 loader override 拒绝条件，不能将这次失败转写成功。

原上传制品 17174261317，480831 字节，47 文件上传记录，SHA256 b2cb15cc86a4496c86663f1527d016674e68e06dd909bec5460eb0a450f23644。API metadata 与日志身份一致；root 未独立下载该 ZIP。此目录只主张完整回取上述两件原文件和原完整 job log。
