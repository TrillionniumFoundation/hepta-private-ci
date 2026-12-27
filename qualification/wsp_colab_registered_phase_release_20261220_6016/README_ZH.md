# Colab private stage 阶段回执与 registered runner 观察：已注册并核验

未来新 private-input 任务现在可记录 provider、claim、preparation、Contents upload、archive verification、child wrapper 与 terminal 的阶段元数据。每个 ENTER 与后续 RETURN/RAISE 关联；回执受原 job 身份和边界约束。生产 sink 的保存失败不改变原函数的返回/异常，不触发重试，也不把 Popen 成功当作科学任务已经执行。

新的 stage-inspect resolver 从原已注册版本选择旧任务的 runner，核完整版本闭包和受支持 ABI，保留 account、owner、profile、registry 与历史状态约束。旧任务没有阶段记录时，不会生成替代历史。

## 实际资格与发布

| 阶段 | 实际结果 |
| --- | --- |
| 新 phase sink 功能资格 | 11/11，通过一次原冻结执行 |
| 新 registered-route 功能资格 | 7/7，通过一次原冻结执行 |
| 普通 source cache | 31 文件、446,391 bytes；全原字独立读回 |
| 两个正式 release | 34 文件、699,492 bytes；全原字独立读回 |
| 正常 native registry CAS | 一次成功；候选17,277 bytes全读回 |
| 注册后原 native 验证 | 一次 exit0，34源和当前 registry 全部核验 |

原 v1 source-upload 因文件接口的 capability/sidecar 规则拒绝而停止，后续进程均未启动。显式 v2 改为普通任务输入目标，经 Root 审查后由同一正常文件接口接受；未改 policy，也未用低级写入替代原拒绝。

新 job/control 是两个独立 sibling release；旧 8 个 release 条目保留。`actual_results/REGISTERED_READBACK_RESULT.json` 是1468-byte完整原件，SHA `c1ddd9de043585689362916b7072921e6ae9b15bbf0092440c4a93492a404e1b`，状态 `REGISTERED_BYTES_AND_CLOSURES_VERIFIED`。

source stage 的实际 CPU/wall 为0.00385346/0.009048683秒；release prepare为0.056786977/0.143967591秒。最终 verifier 原输出未提供 CPU 用量，JSON中保留null；不能将资源上限或网络等待当作实际 CPU 成本。

## 源码与保全范围

manifest列出全部17份生产源码的精确大小/SHA；此目录包含其中14份原字源码及4份原结果。另3份未修改的 historical scope 模块内嵌真实 operator 身份，保持完整原字于私有保全包，仅在 `OMITTED_DEPENDENCIES.json` 引用pin。本目录没有通过改写这些源码来伪造另一份合格闭包。

实际 registry、accounts配置、opaque native version、安装授权输入与完整工具原回执保持在私有证据包，未加入此Git白名单。完整17源准备包：Library `libfile_fde3_f-bb36cfe2dc4c819196a47bf0059a457c_8da960a3c0b48191a74898256d846263`。原34源准备证据：Library `libfile_fde3_f-4fc844aa3a5c8191a0ae63f530979531_8da960a3c0b48191a74898256d846263`。最终核验原件：Library `libfile_fde3_f-0b4a9423270c8191bb6230ec551a2e88_8da960a3c0b48191a74898256d846263`。

这项发布尚不提供真实 Colab private-input 全链 I/O 成功结论。18项功能资格来自原本地Python3.12.16；实际控制解释器为3.14.4，源和native闭包在该解释器上通过准备/核验。新的最小无模型全链probe仍须另行冻结、审核及正常执行；原unknown科学任务没有重投。没有运行新模型、训练或读取新holdout。
