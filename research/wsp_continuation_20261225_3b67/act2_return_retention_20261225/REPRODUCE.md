# 固定首次资格的执行方式

源代码及执行器必须先由 root 逐文件审阅并发布 Git。当前仅完成 source-only
候选，任何这里出现的命令都不是已运行收据。禁止运行原 CAPTURE.py/main、
旧72行模型、Torch、HIA、训练或读取私有媒体。

实际唯一入口：

    /usr/bin/python3 -I -S <SOURCE>/execution/execute_once.py \
      --commit <root正式发布的40位commit> \
      --executor-manifest <EXECUTOR_MANIFEST.json的SHA256> \
      --output <新的首次qualification目录>

SOURCE 为本目录。执行器从 PLAN_FIXED.json 读取完整科学源清单并复制到新任务，
通过 -I -S -B 仅运行 run_qualification.py。它不会调用 CAPTURE.py 的模块 imports、
capture/main；纯夹具只提取其返回路径 AST。完整 source snapshot 在结果档内。

h 使用 /usr/bin/python3 的显式 argv、正常 owned ROG、稳定单次 idempotency_key，
timeout60秒、MemoryMax512MiB、CPUQuota100%、nice15，四个 thread env=1，
PYTHONDONTWRITEBYTECODE=1。child 的解释器、实际 rlimits 和单核 affinity 另读回。
没有自动重试、后备缩减case或阈值修改。

outer 成功的必要条件：权威 job exit0、完整 durable stdout/stderr、RESULT身份
与 PROCESS PASSED、无最终化错误、全部原件清单和8MiB完整ZIP门通过。
RESULT文件中的 passed 单独不能证明实际进程成功。

失败也保存源快照、已有case/partial bytes、stderr、PROCESS/FILE_MANIFEST和ZIP。
若文件系统或硬杀使末尾记录缺失，明确记录缺失，不以聊天或期望值重建。
正常短写场景只对固定纯fixture注入，不修改原主机/模型或放宽任何存储权限。
