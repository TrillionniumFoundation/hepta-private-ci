# Omni 完整权重文本增量：R2 真实失败记录

固定科学发布为 6d07be88157ae02c4e83f8c8604ea3e2e4c49923；仅一次 Colab T4 提交。provider 实际 exit 1；安装子进程真实 wait 0，科学子进程真实 wait 1，两阶段都确认 ECHILD。五份工件已完整获取，独立正式 release 实际 exit 0、phase released、一次释放。H 控制命令退出 0 不代表科学成功。

R1 的初始化接线修复在 R2 被实际检验：同线程、同 executable/argv/env 的 Popen 后端 posix_spawn 对应成功一次，policy violations 为零。此局部事实不将整轮改写为成功。最早新错误是 dependency_gate.module_identity 的 module_record_bytes_torch：实际 torch/__init__.py 字节与 importlib.metadata 读取的 RECORD 校验值不相等。原 fail-closed 门没有被删除或放宽。

保存入口为 130,557 B，SHA256 e0a86783ebcd2e6eb5e573591520bc77ca9aa69c3af36a7a9eab2cad00539219，与 R1 保存入口相同。该失败路径没有保存被比较的 RECORD 行、METADATA 文件和完整来源，因此单靠这份工件不能确定是谁、何时、为何修改；后继来源比对另有独立报告，不能把版本字符串当作字节完整性。不得用新 hash 白名单直接放行。

本轮实际 checkpoint HTTP GET 0、READY 前 neural/frontend 0、文本结果 0、optimizer update 0；没有完成真实骨干加载或模型推理。官方原始 4-shard 权重校验及三模态解码资格仍未闭合，视频也未因此获得支持。旧 UNKNOWN 元数据作业未重交；没有自动重试科学任务。

完整私有 tar.xz 为 1,867,328 B，97 个普通成员、12,803,968 逻辑字节，原目录保留。公开投影仅保存成员身份、两份原 manifest、首错、计数和 fetch/release 的必要字段；不会复制全部依赖源码或公开私有 nonce、账号邮件、会话能力。BYTE_REVIEW 的 true 只表示保存工件与身份一致，不表示科学通过。本投影仅解析原结果，未重新 import Torch、运行模型或申请 GPU。
