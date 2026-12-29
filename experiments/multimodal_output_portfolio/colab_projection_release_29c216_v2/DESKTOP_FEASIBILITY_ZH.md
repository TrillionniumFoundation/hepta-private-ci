# 同一 F/R 科学定义的 desktop 后备边界

本文件仅为源码接线评估；没有新增 desktop profile、安装器或实际请求，也未发 H、加载模型或检查远端资产。根报告的只读 normal `1a2bc1e7f57-49c7-6c06` 为成功、1526/0 两流，显示 x86_64、Python 3.12.3、MemAvailable 约 71.2 GB、空盘约 286.9 GB，常用路径没有 hepta-compute/Colab release。这些是根保存的资源观察，不是作者独立全流核验，也不证明模型环境或当前资产存在。

## 结论

当前固定 `SCIENCE_ENTRY.py` **不能原字作为普通 desktop 程序直接调用**。它要求真实的 `HEPTA_PRIVATE_INPUT_ATTESTATION`、`HEPTA_PROJECTION_CONTEXT`、task 派生 `/content/hepta_owned_projection_v1/<sha>/venv/bin/python`、原 formal router/runtime 身份和 preparation receipt。`science/source/ep_environment.py` 还核 `/content/.../work`、实际准备原件、未复用环境和 39 包/11 源。仅造同名环境变量、目录或 Colab receipt 不能成立，也不是本建议的执行方式。

可以另立明确的 desktop CPU provider 合同，逐字继承实际 F/R 算法与完整保全，在新入口中绑定真实 host=desktop 的 normal/环境/文件来源。它不取得 Colab profile 或 ledger 权限，不使用 Colab UNKNOWN 会话，不修改本 V2 或旧 profile。该路径须单独 source review 和 root 实际资源准入；本文件不把它标为已实现或已资格。

## 最小代码差异

| 位置 | 独立 desktop 版的必要改变 | 必须继承的内容 |
|---|---|---|
| 顶层 entry/输入准入 | 替换 Colab task 路由和 attestation 为完整 desktop normal request、source/argv/cwd/key/host/资源及实际输入 pins；唯一新任务目录 | 四个 observed 的原字、原顺序、source 闭包、create-only、完整 ZIP 和 typed 保全 |
| `ep_environment.py` | 独立验证实际 desktop interpreter 原字、39 包、11 个 Transformers 源、15 assets；明确新环境身份和是否实际复用同字资产 | F32、CPU、little-endian、1 CPU、固定版本/模型、无下载或模型先行假通过 |
| `ep_entry.py` 的合同标识 | 使用新的 desktop CPU 合同值并绑定新 source MF；保留同一启动时刻/硬截止语义 | F 的 12 calls/42 captures/44 frames，R 的 9 calls/29 captures/29 frames，CPU/AS/输出与关闭门 |

`ep_projection.py`、`ep_replay.py`、V2 `ep_replay_readback.py`、`ep_readback.py`、`ep_recording.py`、`ep_boundary.py` 及 13 个 encoder 依赖可以原字继承。真实 NDU pins 501 B 也原字继承。需要新的 source MF 是 provider 和准入差异的明示结果，不能沿用 Colab 的完整 source SHA。

F 仍是四次真实 foundation forward，仅已有共享末端 W 可训练；R 仍是保存 hidden/W/mask 后显式新图 replay，四次 projection、一次共享 W 的 AD，不是恢复旧 PyTorch handle。W、pool、mask、unit 归一化、数值 dtype、输入 shape、同点 cotangent 门不改。没有 optimizer step、tower 反传或自然质量资格。

## 可以保持的执行上限与尚缺实际事实

科学单元仍可声明 work1200 + closing180 = 1380 秒、CPU1260/1320、AS16 GiB、1 CPU、完整科学 ZIP96 MiB、provider 合计128 MiB、每流2 MiB。若另作完整环境准备，保持独立 preparation900秒/CPU240,250/AS4 GiB；总 parent2340秒的 terminal elapsed 准入与本 V2 相同范围。现有内存/磁盘观察不等于这些任务一定按时完成；没有根据观察扩大预算。

最小实际 metadata 闭包应只读取预先已知、根授权的候选环境/资产路径：interpreter 全 SHA/大小/resolve、39 包完整集合、11 实际 source 文件、15 模型资产全 SHA/大小，以及输出 namespace、资源/占用和完整 normal。旧 CPU encoder 成功记录与历史 cache 路径仅可作为定位来源，不能当当前存在或与新 portable binary 相同。当前已知 Python 版本相同不够；缺 Torch/Transformers/资产身份时明确拒绝启动。

输入闭包分别是：

- **F**：一个真实 packet identity 和四份原 observed payload（各不超过32 KiB），由既有授权开发输入的完整原件给出；保存的 4×768 unit-F32 embedding 不能代替这四份真实多模态输入。本包没有新读或复制它们。
- **R**：这次新 F 的完整 archive/report/journal，加同一 value-ticket/W/四个 unit 输出上的实际 NDU cotangent ticket。旧不同 forward 点的 embedding bar、现有 GC 结果摘要或合成 ACK 不可直接代入。调用方仍须完整准入 NDU 图与真实回传来源。

可以优先复用**实际重新核同**的既有 15 assets 与 39 包，而不是为更换 host 重下模型；这个选择必须写入新的 desktop 环境合同，不能假借本 Colab profile 的 `reused_previous_runtime=false`。若缺这些文件，本文件没有授权额外下载或隐藏缓存接管。根可在源/实际 metadata 齐备后选择 desktop 或正式新 Colab profile，两个 provider 的原 normal、资源和身份分别保全。
