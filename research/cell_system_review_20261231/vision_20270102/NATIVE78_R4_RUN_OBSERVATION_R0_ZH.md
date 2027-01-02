# Native78 R4：原 push 运行的排队观察 R0

观察时间：2027-01-02 10:23:56，America/New_York；对应原机器记录 15:23:56 UTC。本记录是该时点的只读状态，不能替代后续实际资格回执。

已存在原 [run 53314664500](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53314664500)，attempt 1、job `165109401164`、event `push`、branch `main`。它的真实 head 是 `71e645f82782bb8ea7dcb3ed016405d93f763e12`，commit 含冻结触发标记 `[PRIOR-NATIVE-R4-ONCE]`。后续审计提交 `47fdfaeba6d0ded3531f61427654b7a1766bfb77` 包含相同控制版本，不能拿它替换原 run 的 head。

该批直接读取 run、jobs 与 artifacts 的结果为：**run/job 均 queued，runner_name 为空，steps 为空，artifact 数为 0**。API 同时给出的 run_started_at / job.started_at 是 10:03:36 / 10:03:37，但在空 runner、空步骤和 queued 状态下，不能把这些登记时间称为环境准备、编译或原生执行开始，也不能把排队时长计为实验计算时间。此时没有可下载的本轮原归档；未声称新的 compile/native 调用已经通过。

原 run 与固定审计提交的 [workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/71e645f82782bb8ea7dcb3ed016405d93f763e12/.github/workflows/hepta-gaussian-prior-native-r4.yml) 和 `CONTROL_MANIFEST_R1.json` 经完整读取后字节相同。workflow Git blob 为 `222eb19f6a800b3bb457c814945623fec29fc617`；manifest blob 为 `bd09817fa8cdb63b5609b81be2b0f654ce23ed50`，SHA256 为 `6cd213b0b2a0d2a5d92e8f0af4adf4be3c33c8cc5713d6a7b426731609c140d4`，与 workflow 固定 capsule 摘要一致。没有重复逐文件物化原 run head 的全部 54 件载荷，也没有用 manifest 一致性冒充实际环境验收。

本次返回的 100 条仓库运行记录覆盖到 09:38:33，早于该 workflow 的 10:03:34 注册时间；其中仅发现这一个 R4 运行。工作流本身为 active，限定 main push、触发标记、attempt 1 和固定 concurrency group。该窗口核对用于避免重复计算，不是未来所有提交的永久唯一执行保证。

当前有限 native78 应沿这个已存在的 R4 原身份接回结果：同一 run/job 的真正准备、受保护 compile、78 调用、保存件 reader、完整 artifact 和原服务终态均需核验。若失败，先读完整原件确定首因；不把新的单借用入口 profile 当作当前面板的额外前置，也不新派发相同面板。此次观察没有 dispatch、rerun、cancel、控制修改或科学执行。完整字段、来源身份与私有连接器回执摘要见 `NATIVE78_R4_RUN_OBSERVATION_R0.json`。
