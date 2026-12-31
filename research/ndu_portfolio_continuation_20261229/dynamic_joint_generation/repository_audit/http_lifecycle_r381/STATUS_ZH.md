# HTTP body stream 生命周期修复

修复实际消费路径中的三处退休关系：route 与 side-failure 在同一写锁中移除/取走；closed 在异步退休成功后提交；持有旧 sender 的通知必须重新确认当前 channel 身份后才能写入 failure。消费者 Drop 和请求取消同时清理两张表。

五项回归源码使用公开 connect/http_request_stream 与生产通知分派，覆盖预算耗尽后放弃、256 帧 FIFO/第257帧失败、recv 取消、EOF 单锁退休和旧通知不得复活错误记录。原字节/帧预算及错误格式保持。

根侧已全文审生产模块、全部修改与五项回归，且对当前研究分支三个原文件逐字匹配，八项正反 patch 重建通过。新测试文件原本不存在。既有 Cargo.lock 的 NDU 两个本地依赖保留，未改锁或依赖。

编译、just test -p codex-exec-server、just fix -p codex-exec-server、just fmt 尚未实际执行；本提交是待正常门验证的实现。完整源码和合同包为 Git blob 9540f18265af1fcdf53bf4118a24ba6e786e1cc6，50 个成员，SHA256 544d8fe772e93a3ca1302b63e7e8b48a393cb4cc3eb24a9374aaa6b41428e810。修复未宣称在无活跃 Tokio runtime 的析构路径完成普遍清理保证。
