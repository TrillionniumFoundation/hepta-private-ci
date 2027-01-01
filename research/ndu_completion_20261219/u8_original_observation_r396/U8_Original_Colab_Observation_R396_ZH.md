# 原 Colab U8 任务：正常对账仍为 UNKNOWN

本轮恢复了原 release 中 reservation_retirement.py 的完整源码，5,717 字节 / 18d13c75f9cc3b99457fec040307bc0b9244408769ee8136964d93edb54b4b67，并核对它与原正常 inspect 路径的关系。源码只作为审阅原件；没有改写 release 或替换 provider。

随后按原任务 `ndu-owned-generation8-282018-colab-qiqian-v1` 调用一次正常 compute inspect。该观察进程 H job 为 `1a2d211f762-5600-1405`，原请求 digest 为 `dbcdd0265ca1f3d6da2494cc09835d5dcf8d29490c1c2c5a3e034b8a4466fc83`。观察进程 exit 0，终态和完整双流确认；stdout 17,805 字节 / d52bbc398b4a08d698cb6ca74ddd4cb29a228cb91e9d678b7c07a312add03732，stderr 为零。

| 原任务字段 | 此次正常观察 |
| --- | --- |
| router state | RECONCILIATION_REQUIRED |
| provider job | 5028c63b-60b4-4906-9abf-728055da6c4a |
| run state | unknown |
| submit_attempts | 1 |
| error_code | ReadTimeout |
| cloud_execution_stopped | false |
| artifact_manifest | 空对象；没有新的科学结果 |

观察命令成功只证明正常对账路径返回，并不证明原计算已经结束、从未执行或可以无责重提。正常 inspect 可能更新本地 observation journal，不能称作纯本地静态读取。

原 helper 的退休条件要求原任务的可验证终态、停止与输出等证据。仅凭当前资源列表没有该 runtime，不满足这些条件。因此保留原 UNKNOWN、原一次提交和原 job 身份；本轮没有新建替代任务、重发科学计算或确认释放。

完整原 source-read、H request/start/status、两页独立双流读取及原 stdout/stderr 保存于私有 Library 包。Git 只保存本任务的明确状态、原件身份和所审 helper，不发布无关账户/资源明细。时间字段保持原回执字符串，不把主机日期用作本轮用户日期。
