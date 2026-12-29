# 独立 fresh forward → 新 N1 的最小前半段

本包是一个新的 source profile 和一次性 normal 命名空间。它没有执行过模型。旧 V5 F 的 source、任务、输出与失败记录不变。本包只接受 stage=forward；保留的 replay 数学文件是原完整源码依赖，不是本包授权的运行入口。

## 实际闭合什么

根可以在 unit 02 或 03 中选择一行，读取该行四份已准入原始媒体，在一次新的 normal 内执行四个原 foundation encoder forward、四次共享最终线性投影、四次原 pooling/normalization。原计数仍为 12 次调用、42 captures、44 frames。新票据归属于本包实际 source manifest 和本次 normal。下游必须先核完整成功 normal、receipt、ZIP、原 typed store 和四份 raw，再新建 400-state/common prefix、抽取 action/event、只生成选中分支。

首次使用的是原已准入 02/03 媒体的**新一次计算**。这不扩大媒体形状或数据集覆盖，不把相同媒体说成新样本；不复用旧 H/mask 来冒充新 tower forward。共享最终 W 和 foundation weights 原字固定，0 optimizer、0 foundation 参数训练、0 质量/target 调用。

## 最小源码差分

相对 08d556f6 的四个既有文件发生变化：

- `controls/desktop_io.py`：新的 source/normal 根。
- `controls/desktop_contract.py`：新的 key 前缀，公开 unit 只接受 forward。
- `CONTROL.py`：unit/admit 两条 metadata 路径只接受 forward。
- `controls/desktop_environment.py`：当前环境必须通过原 V6 的那个精确 wheelhouse 转移，仍逐字扫描全部当前目录；同时把完整转移原件记入 typed preparation record。

原 `source/` 九模块、九个 encoder helpers、DESKTOP_ENTRY、完整 normal/receipt/typed admission、模型/包/实现源 pins 均原字。58b6 的 19 个算法/helper/source-pins 门及 ep_environment/ep_entry 门因此仍可直接使用。没有 monkeypatch 或伪造旧 normal。

## 环境身份

仍复用真实 V4 preparation `1a2bcb607c7-49c7-8869`、MF `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`，不重复 pip，不复制 1.49GB 模型。

当前环境入口另核原 V6 `desktop_transition.py` 原字及其两份真实 observation。仅准入已观察的 12 个 wheelhouse wheel 删除（281284949 bytes）和 wheelhouse 目录两个时间词；完整 installed venv 23088 行及所有其它字段仍精确。原完整 inventory SHA 为 `3d5387fde34199e7900500f8181fe21233d0a8b38bbadc099392835444d89bf3`，精确转移后 SHA 为 `ba5206a32d4eecf458f472ffd4df06a7564a9b4feaf16e3ebfc8539c02446c97`。若当前另有改变，本包拒绝；不能把这份历史 observation 当当前无变化证明。

完整 39 distributions、15 assets、11 Transformers 源、实际 Python3.12.3 二进制、NumPy/CPU Torch 配置及 source before/after 仍由原实现核。部署时当前可用内存还要实时核，不借旧资源样本。

## 资源和真实性

保持原 1200s work、180s close、1380s 总绝对期限、1440s normal、CPU1260/1320、AS16GiB、1 CPU、96MiB 原档上限。02/03 保留原第一/第二 allowed CPU 选择规则。预算没有为新 source 放宽。

成功只来自实际终态及完整原件，stderr 仍先核成功再按原 V5 完整 loading-progress grammar 分类，未删一字。失败保持原错误和 durable prefix，不能通过进度条推成功。旧 F 的通过不填入本包新 actual 槽位。

普通 metadata CONTROL 的 `passed` 只表示原件/请求构造通过，不表示模型已运行。旧文稿与旧失败 provenance 是继承历史，当前允许范围以本文件及实际新 manifest/normal 为准。
