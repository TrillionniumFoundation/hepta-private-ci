# H4/HMI 首次正式准备：原始失败与接合

独立审阅的候选为 `ff78f483313ddb5feefa0789144c0a9f5c8d58f5`，tree `a895a0dbeb35229c0577491135e9f69a5c944800`。

辅助文件安装已成功：desktop job `1a2cc1b623d-13a23-4737`，H0，完整持久双 EOF；实际 OWNER 与 GATE_INPUTS 全文 pin 等于已审源码。

唯一 prepare job `1a2cc1c02c5-13a23-4755` 返回 H1。Git init 与 remote add 返回 0，fetch 返回 128，原 stderr 为 curl 56 connection reset、unexpected disconnect、early EOF、invalid index-pack。没有开始编译、测试、fix、fmt 或 qualification，也没有把这次网络故障计为源码或测试失败。

原首错仍是 `query failed: git_fetch`。随后三项 cleanup observation 因 checkout 尚未建立而失败，均保留在 RESULT，没有覆盖首错。直接启动的三个子进程均已终止。

完整失败包含 36 个原始成员，222,280 bytes / `0cd558bdd3bc8a05b09e86624473a802d16c64096a780eb3b7e19245b0ea5270`。root 逐成员核对、完成 39 项请求/源码/状态/双流接合，并独立解开 13,483-byte 原 gzip/tar，核 CRC/EOF、全部 15 个成员及 46,061 bytes 原内容。没有重放 prepare。

失败根目录继续保留。后继必须使用独立、明确的新恢复请求；正式测试资格仍未取得。新传输和已完成的研究核验分别计账，任何先前通过的测试都不替代这个候选的正常门。
