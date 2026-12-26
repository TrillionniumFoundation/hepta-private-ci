# 注册式 E6 → P641 隔离事务

## 当前交付

新增独立 `RegisteredP641Transaction`，仅覆盖原 `P641Transaction` 的 constructor、`_guard` 和 `_execute_locked`。原 `_write`、`_read`、`_call`、`execute`、`detach` 直接继承，旧源文件不修改。此交付是可审查的 host 事务适配器及明确假服务资格；尚未运行该资格，未接入生产 dispatcher，未创建真实 HIA service、owner 或 native 调用。

目标是把已通过 32 项 host 资格的 `registered_e6.py` 接到原有 P641 返回 buffer 证据链。它支持同一固定 E6 布局下的显式注册基底，不再把唯一历史 base 的 SHA 写死在新事务里。注册身份不是授权：可信调用者仍须批准准确的基底、revision、半径、唯一候选及原生工件。

## 注册与隔离域

新 schema 为 `hepta.weight.registered-e6-p641-quarantine-transaction.v1`。字段集合是旧集合删除 `radius`、加入 `registration`。后者严格只有五个字段：

| 字段 | 含义 |
|---|---|
| `layout` | 固定 `e6-json-f64-85x48x4-head147-v1` |
| `model_revision` | 有界显式模型版本，不是原生 kernel generation |
| `checkpoint_sha256` | 完整原 gzip 的 SHA256 |
| `maximum_radius` | 正、规范、约分的 Fraction 字符串；分子分母各最多 4096 bit |
| `profile_id` | codec 对布局、完整容器、网络、保护字段、版本和半径计算的身份 |

`generation` 独立要求为正 uint64 的规范十进制字符串。`7` 和 `18446744073709551615` 是资格中两个与模型版本无关的正常值；零、前导零、数字类型和越界值拒绝。owner 和 target slot 只接受 `p641/registered/` 前缀下的有界名称。新事务仍最多两个 native 接口请求；这不表示运行了两个神经前向。

网络布局为 4,324 个 binary64 编码词。仅原 `w2[:3]` 的 144 词与 `b2[:3]` 的 3 词可变，其余 4,177 个网络词及非编辑 JSON 字段受保护。预算直接使用保存词与注册词的精确 Fraction 差，不以请求的 delta 代替实际差。零词变更返回原 gzip。

## 七个实际加载源与 preflight

`source_files` 必须恰好绑定 codec、新 adapter、旧 transaction、native_quality、p641_words、artifacts、errors。每个描述符的绝对规范路径必须等于对应实际加载模块的 `__file__`，模块必须仍在 `sys.modules` 中，七个路径互不相同。具有同样字节的另一份 source 文件也不能代替实际加载路径。

所有这些文件、kernel source、完整 before gzip、before network 和唯一 stage network 均通过原 `native_quality.read_bound` 读取，不放宽 no-follow、目录权限、普通单链接文件、4 MiB 上限、完整 hash 或读取前后身份条件。guard 还核对 service implementation、完整原生 image、元数据摘要、精确 borrowed-buffer ABI 和唯一 export 域。

运行时 source guard 不能撤销导入时已经执行过的代码，也不构成对同权限恶意 monkeypatch 的隔离。**导入前 source 身份检查由可信启动器负责。** 本次假资格在导入前同时检查七个绑定源和旧包 `__init__.py`、`native_lifecycle.py` 两个传递依赖；它不导入 HIA SDK。需要生产接入时，应由已有受信任工厂注册新 profile，而不是把任意 Python 路径升级为执行权限。

## 同一 owner 下的字节链

1. guard 从完整基底重建注册 snapshot，核 profile_id、旧完整网络、唯一 stage、受保护词和实际半径。
2. 在创建 owner 前持久化原请求 INTENT。forward patch 来自 `codec.make_p641_patch(snapshot, stage)`。
3. 沿用 `_call`：成功 terminal、generation、artifact、两个返回 buffer 的来源、完整字节 hash、lease 和 ABI 元数据必须一致。readbuf 不得改变。
4. actual_stage 必须逐字节等于预绑定的唯一 stage。`codec.materialize_candidate` 只使用该 actual_stage。
5. inverse 使用旧 `p641.patch(actual_stage, snapshot.network)`，其调用输入必须就是 actual_stage。
6. 只有完整 inverse buffer 等于注册的 34,592 字节网络，且 `codec.restore_candidate_bytes` 重验候选身份与 receipt 后，才返回完整原 gzip。恢复本身不靠重压缩；候选验收仍重物化，所以跨 zlib/codec 环境可能 fail-closed。
7. 同一 owner 按唯一原 acquire 映射 close。只有恢复、guard 和 close 均成功才写 `FUNCTIONALLY_RESTORED`。

成功 receipt 明确 `quality_evaluated=false`、`live_model_revision_CAS=false`、`production_adopt=false`。该事务证明的是整数词 patch 及隔离容器恢复的功能链，既不证明 native binary64 神经算术，也不验证模型能力、策略收益或活跃部署版本。

## 失败与回放

沿用原 intent/cold 顺序和持久化规则。preflight 失败为 `NOT_EVALUATED`，不产生 owner 或 native 调用。已有 INTENT 且没有 DONE 为 `UNKNOWN`；换请求 key 不得重用原会话。成功原 key 仅返回 `HISTORICAL_RECEIPT`，并明确不声明当前部署状态。冷启动无 INTENT 时只检查，不执行。输入发生变化后，后续读取可更早因 guard 返回 `NOT_EVALUATED`；这仍不准许重放，原未完成 INTENT 仍保留。

丢失 forward/inverse/close 回执不自动猜测效果，不新建 owner、换 key 或自动执行补偿。阻止重放的范围是同一受绑定 journal/profile/owner；不能把它宣称为阻止另一个管理员新授权会话的全局去重器。

## 冻结的假服务资格

固定 40 组 host 资格，使用未修改的 `p641.reference` 作为独立字节规范。fake service 的 image 明确是不可执行字符串；不使用官方 SDK、不编译或运行 HIA，不请求 broker，不调用 Actor、不构图或拟合。所有称作 invoke 的效果都属于假服务。

两份已存在容器分别是完整原 E6（172,222 B，`da7e7701…`）及 v6 `direct_wait` fit-only 容器（161,927 B，`1292ce86…`）。两者分别注册并保留自己的全部原字段；并不将 fit-only 元数据当作完整模型容器的可互换版本。固定三个微小坐标请求只用于字节事务资格，不按收益选参。

覆盖：两个非一代 generation、零修改、完整 gzip 和 actual-stage 逆链、原 key/新 key/冷启动、未完成 owner 与丢失回执、陈旧基底/revision/profile、CRC 损坏、非有限或越预算 stage、受保护词、实际加载路径和 hash、kernel pin、原生 image/metadata/ABI/export、service identity、错误 generation/namespace/registration、symlink/hardlink，以及调用后 stage 文件变化。每次拒绝都检查没有意外新增 owner、调用或 close。

一次执行上限为 CPU 20/21 秒、wall 30 秒、外层 35 秒、256 MiB、单核、nice 19、每文件 2 MiB。16 MiB 是**完成时总工件验收门**，不是所有失败状态的系统目录配额。launcher 以独占目录和 INTENT 阻止隐式重试，保留 stdout/stderr 和完整退出/资源回执。资格需在源码与协议审查、Git 预注册之后首次运行；当前尚无结果。
