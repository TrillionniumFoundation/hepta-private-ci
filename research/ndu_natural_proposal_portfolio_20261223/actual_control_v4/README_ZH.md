# 原 a16 五 checkpoint 的 V4 实际 portfolio 接线外控

本候选是 source-only。它不执行新训练，也不重新选择 checkpoint；在完整源码冻结与 Root 的一次执行 GO 之前，不启动实际 adapter 或 gate。已有真实结果先于本次诊断存在，因此这是固定全纳入的事后数学分析，不声称本外控在原训练结果之前冻结。

## 固定问题

固定来源是原始 capability-train 科学 ZIP e59ad0d05752501e9519f7cc1b23d8dc2a38e290ae55384a6bc1372bca22100f，以及已在输入准备中核验并逐字复制全部65成员的原 a16 独立审计保全包 6e77ee8af066140b2a2dfb6d9b3183473dbd8c64ca6798ae8dedd1dbfcf6e6f2。本外控重新绑定的是固定准备回执、全部51个audit_root副本和10个外部输入原件；不重新hash这个65成员ZIP本体。按原始顺序保留 initial、supervised_08、supervised_32、joint_01、joint_02，包括未选候选。通用 adapter 的 1/3/5 schedule 已由单独资格覆盖；本次实际控制严格要求五图，不把一图或三图改名充数。

每个 checkpoint 重新由原八棵完整树构建 typed law、公开历史条件后验及 finite model。每图都保留原 actor baseline、FREE 和 hard failure=0 两个固定请求。FREE 表示没有新增完成/模态约束，原完整终端 fee 仍在 reward=G-fee 内扣一次。返回状态、区间、策略或不可行/未决原件全部保留；不按结果删除 checkpoint 或另选参数。

这只覆盖固定生成器、有限完整公开历史、terminal-only entropic CE、原正 floor count16 策略表类。它不证明共享神经网络能够实现任意表，不证明一般递归 NDU、连续全局约束 LP 或全模态泛化，也不部署新策略。新 LP optimizer 的接线属于另一份协议。

## 原件准入与本次新增进程

INPUT_SPECIFICATION.private.json 的精确 SHA 为 5407b1f0b333c60cba1c57fc6bbf31594115e9dea2e49006bab4ed25b0344299。它使用新 a16-proposal-portfolio-inputs-v1 schema：原 science archive、完整 audit_root 以及 terminal/manifest 双身份，外加 config/build/cfb 控制源码、原 control aggregate、两份原 process receipt 和四份原 stdout/stderr。没有补造旧 receipt 不存在的字段。原运行时路径仅作为原 argv 元数据；当前逐字副本路径不冒充当时运行位置。

源准备已从固定 65 成员包无损复制全部原件、绑定 51 个 audit_root 文件，并逐字段检查真实九字段进程记录及四流 SHA。准备没有解读 terminal 中的质量值，没有打开 science ZIP 成员，没有重新执行原审计。完整输入准备回执 SHA 为 6a99deb125eeae693058adacac2caa450bb64c7ff6ece0fc4d2766153168d642。

外控先绑定 V4 唯一资格的原 terminal、完整 ZIP 和已留存的原生 native status：job 1a2a4748c1d-d253-155ad 的真实 exit0、完整未截断1271B stdout/0B stderr、ae053418/21096cdb 身份、19项及172个完整 child 原件。新第19项调用生产 RESULT writer，完整非整数 Fraction summaries 与原五图 BINDING 逐字对应；其来源准入与完成 metadata 仍明确为合成，未声称实际原件 CLI 已在资格中执行。这里仅复核已完成资格的原件与完成条件，不重跑资格数组或优化器。

本次最多启动两个新 Python 子进程，顺序固定：
1. 一次 a16_driver.py，完成全部五图及十个请求。
2. 仅在 driver 真实 exit0、完整139原件和终态成立后，另一个 fresh process 执行 a16_gate.py；真实 driver exit0 值作为其原进程门参数。

两次子进程都在 -I -B 下先核完整81源精确命名空间及每字 SHA，之后才导入候选。gate 执行原 a16 完成门、检查保存的 law/policy/physical arithmetic 与全部归档字段；它不重跑旧神经模型、encoder、HCSN、decoder、训练 optimizer 或 bank，也不作为第二个独立优化器。新 finite-model 指数系数/CE 区间计算属于本次明确的数学后处理，不能称为旧科学重演。

## 来源与模块

once_inputs.py 从已公开 dbe306/cbea 外控只更新候选 manifest pin，原源准入与保全函数未改。actual_process.py 显式移植其统一进程组收尾，仅更换实际后处理的 role/意图字段；actual_artifact.py 移植 inventory 和 fsync/完整读回封包规则，并增加本次固定139文件、五图和独立 gate 的接线核查。actual_input_binding.py 只更新 V4 资格的真实 job、terminal/native/archive 身份和19项计数。run_actual_once.py、actual_process.py、actual_artifact.py 与已审 cbea 控制逐字相同。完整静态差分及各文件身份另行保留，旧 dbe306、bb557、cbea 和首轮失败原件不改。

## 有限资源与失败保全

driver 与 gate 各有一次 300 秒初始等待。每个异常或残留进程组共用一次 10 秒 monotonic cleanup deadline，最多一次 killpg 与一次 wait；实际 OS 延迟单独记录。leader 或进程组仍存在或无法确认时，保留 raw 前缀和完整日志，标记 HOLD，不对仍变动的目录制作完整 ZIP，也不重新派发。正常退出也检查进程组消失。

原 driver 的192文件/128MiB总门和176次/120MiB正常前缀门完全不变。其固定五图成功 namespace 为139件；outer 的源码暂存、原请求/元数据、两组完整日志和封包另限512件/160MiB。原 science ZIP 与资格 ZIP 在本次运行前后逐字绑定；原完整65成员审计ZIP的核验发生在既有输入准备阶段，本次经固定6a99准备回执、51个audit_root副本和10个外部输入原件绑定其来源。三个完整ZIP保留在既有耐久位置，最终ZIP不把它们重复复制为自包含科学归档。拟 native outer 为1CPU、1GiB、900秒；资源上限不保证成功，更不保证任意长度异常都可封包。

CONTROL_CONTENT 始终 passed=false，直到全部真实退出、原件/源后核、独立 gate、完整ZIP fd fsync、CRC、逐成员 SHA 与整个 raw 命名空间复核之后才写最终 terminal。任何最终化失败另留覆盖成功的失败终态。旧成功字节、已写前缀及原日志均不删除。native outer 自身完整 stdout/stderr/status 必须在原运行时另外保全。

## 时间与结论范围

源准备/输入核查、两个子进程、归档阶段分别计时。outer 时钟从完成前置源/spec路径检查并创建私有输出目录之后开始；子进程300秒从其 Popen 前开始；终态总时长截止归档读回，不包含其后的终态写入和 native 收件。这些是后处理及存证成本，不是原模型端到端训练或推理速度。原 terminal fee 未计 phase compute，本次不重定义它。

本源码准备阶段只读取源、原控制元数据与原字节身份。实际质量字段与五图数学结果将在未来单次原件生成后由 Root 按既定范围审阅；本文件没有预报正负结果。

## 首轮失败与本次版本边界

首轮实际 job 1a2a45ec96b-d253-1533f 的完整251成员 ZIP（21,075,510B，SHA256 562587be666ef46b4afbde410553d29940a74c2fd8dee54c0e6b3345f4d63cee）及原日志保持原样。其五图/十请求数学记录已保存，但顶层 RESULT 的普通 JSON serializer 拒绝 Fraction，driver exit1、gate 未启动，外控接受0图/0请求。不能把那些保存记录改称成功，也不能把0接受解释为完全没有执行数学。

本次候选 ae053418 只把 RESULT 写入改为既有 exact Fraction canonical，相关数学模块和 gate 原字节不变。新的 outer 在同一5407输入、同一五个 checkpoint、同一10个请求上等待独立 Root GO 后最多执行一次；它是明确记录版本变化后的新请求，不是未知任务的自动重试。不会选择或重训 checkpoint，不会删除原失败，不会从旧失败输出拼装新成功。实际 gate、真实进程退出和完整原件仍须全部成立。
