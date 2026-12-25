# Complete policy-column：40 项有限语义入口

## 当前交付与执行范围

本包是 SOURCE ONLY。只有 Root 在全文审阅、发布与独审闭合后可以派发 REQUEST.json。当前没有 import、AST、fixtures、Rust 编译、模型、decoder、LP、exp/log 或 H 执行；所有 actual 字段保持 null。

唯一候选为 candidate_v3，加 candidate_v3_fixture_revision_01 的一个 fixture 模块覆盖。v2、v3 原目录及未完成的 fixture_execution_v1 都保留。原 32 个名称、预期结果与数值/物理门保持，后接 8 个信息结构用例，共 40 个：5 个返回、35 个指定拒绝。不会先执行旧 32 项再称新源已通过。

v3 核验证固定 observation/action catalog 下的完整历史一致性；不允许同一可见历史因隐藏 atom、context 标签或节点标签而选择不同动作。新的索引反例同时修改 node 与所有对应 trace index，并注册另一合法 action_id；旧 verify_path 对三个完整合成路径均须先返回，新目录门才必须以 frozen_action_index_binding 拒绝。

## 精确来源与装载

入口固定 candidate_v3/SOURCE_MANIFEST.json 4118 B/368d92362eb90e1b6461c860fa6b7165ef095dcf6ed10cbee454b54cf39c010e，覆盖其全部 13 payload。另固定 overlay MF 2030 B/570464d0b23eb9987bc818e8a7d620ec8bd4972e6087f56fb11dba1f46c79f66，覆盖全部 6 payload。

v2 MF 3900 B/58e4941f8503aafc6a2bde07dea5fcf93d85d8b1169815ddf1a2b78b02d0e5fd 仅用来独立接合五份既有 materialized Rust 文本。完整核这五份字节不能证明 Rust 已编译或已集成；任何报告都保留该区别。

自有 SOURCE_FREEZE 由请求的 --freeze-sha256 绑定，精确列七个输入：入口、进度 fixture 副本、fixture 最小 patch、SOURCE_BINDINGS、CASE_ORACLE、本协议及 producer 事件合同。自身 freeze 不循环包含自身 SHA。

完整首次与末次输入各 36 件：解释器 1；本入口 freeze+七件 8；v3 MF+13 件 14；v2 MF+五 Rust 6；overlay MF+六件 7。全部记录 bytes/SHA、dev/ino/mode/uid/gid/nlink/size/mtime_ns/ctime_ns，首末一致。源不依赖目录计数；不打开任何工具控制侧件。

七个 Python 模块按固定顺序从已核的完整 raw bytes compile/exec。不会先核一次再由 loader 重新从文件读取候选。原 fixture 的四个 hunk 只加入 begin/record 回调，16 增、5 删；旧断言、拒绝代码、调用次序不变。信息 fixture 模块采用最终 overlay 字节。

固定解释器是 /usr/bin/python3.14，7477160 B，SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，版本 3.14.4。请求 -I -S -B，显式拒绝 -O。已加载模块的路径限定在冻结项目文件或 /usr/lib/python3.14；这是路径包含检查，不冒充 158 文件全 stdlib 身份或完整 native 映射认证。

## 固定资源与真实计量

| 项目 | 上界与计量 |
|---|---|
| 时间 | 源内工作 20 s；成功收尾 27 s；外 H 30 s；全部从入口最初 monotonic 时点累计 |
| 外 H | 512 MiB、CPU 100%；由 Root 使用已冻结请求实际施加 |
| 普通输入 | 32 MiB 聚合；单文件 8 MiB；128 次完整 read 尝试；2048 次 read；单块最多 65536 B |
| EOF | 每文件按 size+1 预约，必须实际见 EOF、精确 size/SHA；返回字节先登记再检查 |
| 写入 | 4 MiB、6 次 put 尝试、4096 次 write；其中 512 KiB 留给失败记录 |
| fixture stdout | 完整捕获最多 65536 B；不能截断后声称完整 |
| 案例 | 40 个 start/return；额外三个旧 trace precheck；没有新增案例或重试 |
| 数值 | 原每次 export 的 Work/位帽不变；入口不编造全流程 Fraction 总数 |
| 装载 | 七次 source compile/module execution，attempted/returned 分开 |

读取先预约，再缩块读取；actual read/write returned bytes 在约束检查之前登记。读写异常时 close 另记 cleanup，不替换 primary error。每个输出 O_EXCL/NOFOLLOW，0600，fsync，再核普通单链接、自有 uid、完整大小。新输出目录 0700，已有目录直接失败，不清理或覆盖。

工作阶段 SIGALRM 与协作 checkpoint 同用 20 s；随后重设剩余成功收尾窗口到原起点 27 s。源 SHA 末读、模块范围复核、两个结果与 MF 全文回读、输出库存、stdout flush 后都必须经过最终时间门。源码内计时不是硬实时内核保证；外 H 30 s 是独立上限。

## 两个完整结果与失败语义

FIXTURE_RESULT.json 保留全部 40 项的 not_run/started/passed/failed，原 fixture 完整 stdout 与原报告、首错及已发生 cleanup。RESULT.json 另保留来源首末身份、模块位置、费用、工作 wall/CPU 和收尾前状态。OUTPUT_MANIFEST.json 绑定这两件完整字节。

正常路径写三件后逐件完整回读，再核精确文件集合与总大小；最后 stdout 给最终 IO、wall/CPU 与三件 pins，flush 后再过 deadline。RESULT 中 pre_finalization_ok 只描述写结果前状态，必须同时有真实 H exit 0、完整/持久/终态确认和 stdout/stderr 双 EOF 才能称本次资格闭合。

用例首错后不继续后续例：当前项 failed，尚未开始项 not_run；预期指定 ColumnError 只能在原 fixture 的精确错误代码相等时通过。AssertionError、global deadline、任何不匹配异常不得当作预期拒绝。

收尾异常保留已有 RESULT 与 partial 文件，以预留预算尝试补齐尚未创建的两份失败结果，再写 FINALIZATION_FAILED.json，实际退出必须非零；不会覆盖已创建文件。若文件系统写入本身失败，不能保证两件落盘，stdout 会保留具体失败。若输出根已经存在，根本不向该目录写入。晚期失败记录可使用 27–30 s 的外层余量，不能将超 27 s 转为成功。

首末稳定检查失败、源码装载失败、未运行例、晚期错误与预期语义拒绝分开；零运行/未执行不填 passed。原 v2 F1 及早期未冻结入口不是本次执行成功证据。

## 科学与集成边界

这些案例只认证有限合成资料下的 exporter 逻辑：同物理 count law 的 root moment、物理期望成本、逐路径预算、完成证据字段、160-bit 原区间、以及相对固定 catalog 的适应性。它不认证输入真的由模型/decoder 产生，不证明真实可观测性、总体分布、共享参数最优、全模态推理或训练效果。

160-bit interval 无论宽度是否为零都保留 interval 类型；不能静默送入 128-bit exact solver。action Q、平均 conditional CE、tilted expected cost、无误差界 F64 或未完成 decoder 继续明确拒绝。当前 Rust owner 与单动作 JointEntropicEstimateV1 缺完整资料时继续返回 Unsupported。

PRODUCER_EVENT_CONTRACT_ZH.md 给出现有 owner 的最小真实接线方案；它是后继实现合同，不是手工造历史、自动执行额外模型或默认获得控制权限的许可。
