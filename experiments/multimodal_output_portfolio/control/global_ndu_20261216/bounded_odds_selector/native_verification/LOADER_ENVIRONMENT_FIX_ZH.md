# Native step 的继承加载环境修复

原 run50176610830 的完整回执已归档 cae7a358。setup-python 的 LD_LIBRARY_PATH 与原 runner 的空加载环境合同冲突，原生 child 实际启动 0 次。

本次仅给 workflow native step 添加三个 YAML 行：env 及两个空值 LD_LIBRARY_PATH、LD_PRELOAD；新 Python 进程从开始即接收空值。原 bounded_runner.configure 的拒绝条件完整保留。没有放行任何非空覆盖，没有改 Python 3.12.16、Linux 平台、上游源、170 操作 HIA、oracle、830/830 病例或 60 秒/20-21 CPU/256 MiB/单核资源。运行时仍必须满足原检查才能进入计算子进程。

RUN 18 个 source pin 中只改变 workflow 的 bytes/SHA/Git；其余 17 个逐项与原 RUN 相同。新的独立 Actions run 仍只接受 attempt 1。原失败 run 不重写，原缺失输出不补造。当前这份记录是 root 全文静审，新的实际结果尚待原回执。
