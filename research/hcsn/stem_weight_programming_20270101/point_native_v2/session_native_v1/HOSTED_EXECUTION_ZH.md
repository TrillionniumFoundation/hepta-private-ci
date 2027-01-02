# 相同 Session 候选的托管环境执行

本地首次执行源码固定于 `53bfbd38253a982918297f9bdb3ee144f1447875`。
原 Session、11 项资格程序、23 项输入锁和 point 的独立 admission 均保持原字节。
本地 Python 3.12.16 的 fcntl 未提供 F_SEAL_WRITE，11 项案例在 point 镜像加载前
报相同环境错误；实际 Program 与 point FFI 调用为 0。首次失败原件另存，后续结果
不得覆盖或替代它。

## 物化与执行

`prepare_hosted.py` 从真实、洁净且 HEAD 匹配的 checkout 读取固定输入。
它核对原整数 tar.xz 和首次 point CI ZIP 的完整 SHA-256，仅复制 23 项冻结源/
模型/整数包文件及 22 项 point 原件；每个成员再次核对长度和 SHA-256。
归档只提供既有原生镜像，不重新编译模型，也不执行原 point 的 4,716 点矩阵。

新 `hcsn-session-native.yml` 在原 PR #8951 从 `cce60240979b8101f9aafe4dff83be95592b15c2`
更新的 synchronize 事件中启动一次新的托管 Session 集成，采用 ubuntu-24.04 和
独立 NumPy 2.3.5 环境。这个新设的实验流程仅消费指定的 ref 转换；既有 required CI
和已完成的 point 首轮 workflow 没有改动。GitHub 的 synchronize payload 在官方
Octokit schema 中明确要求 before/after 字段。

物化前后核对 checkout；`run_session.py` 在冷子进程前后核对全部冻结文件。
stdout、stderr、实际退出、完整 trace、失败、物化记录与依赖安装报告均保留。
本地 attempt1 与 hosted attempt1 属于两个已明确记录的环境，不能合并成一次通过。

原 point ZIP 是首次 CI 的不可重建运行记录，按仓库既有精确路径资产机制登记。
仅登记该 628124 字节文件，原 blob 大小阈值、scanner、验证器和失败条件均保持。

本阶段不操作应用或手机，不改变权重，不接入 Workflow，也不授予动作权限。
原始整数镜像的单步资格、point 连续坐标资格、新 Session 集成分别记录结果。

参考：https://github.com/octokit/webhooks/blob/main/payload-schemas/api.github.com/pull_request/synchronize.schema.json
