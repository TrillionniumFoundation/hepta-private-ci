# Mac 隧道恢复后的原请求对账

原受测候选仍为 e468c34cfab97c3649c9cfb0082ae7f02823c311；本次只读观察不重新宣称工作树或原生测试身份。

认证 SSH 实际恢复，回执为 healthy，149.313 ms。按工具的明确幂等合同，使用此前完整 host/executable/argv/cwd/stdin 和原键 b949-round6-e468-native-six-stage-queue-20261230 精确对账；返回 `job start index unavailable; no new launch`，未返回 job ID，未新建队列。

原 evidence 目录的 BAZEL_LOCK_RETRY4_STAGE.json 可以完整读回，源/两锁与既有通过记录一致。SOURCE_AFTER_BAZEL.json、QUEUE_PLAN.json、01-agentd-lib.json、06-worker-native-capture.json 在明确的四个路径均返回 FileNotFound。原生 dispatch 的终态依然未知；文件当前不存在不能证明历史从未执行。原始 timeout、后来 tunnel 断开、此次索引不可用是不同观察，均保留，不能改写成通过或确认未启动。

两份相邻 JSON 保存本次精确回执及既有 Bazel 文件的完整有版本读回。没有复制其他任务的私有 request history。未改原 checkout、原请求 key，未启动重复作业；独立 Ubuntu workflow 的结果将只归其实际 source SHA，不回填这个 Mac 队列。
