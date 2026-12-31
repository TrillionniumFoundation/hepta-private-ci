# Dyadic 24 候选 + 8 原后端：独立运输协议 V1

状态：SOURCE_ONLY_PENDING_FINAL_RUN。此运输只准备新任务，不把预计输出写成实际结果。科学包为已审完整 67 原件，其中 63 payload + 4 顶层元数据；逐字固定原 freeze f74e7bb770dad9449aa268675b3bc66315d01eb820b5369344542a745846b46d，不执行或重生原 freezer。

## 1. 一次执行和来源

稳定请求 ndu-dyadic32-ca8ebade3ce1-v1。所有路线合计最多一次科学执行，自动重试为零；任何 UNKNOWN 只观察原身份。原 Uniformization、六项 Rust UNKNOWN 与其它任务均不受本任务影响。

优先 HeptaRuntime 普通 Colab public-ml-600s-work1g-art32m-v1：正常 plan、正式准入后 execute 一次、同请求 collect、仅自有资源正常释放。该 profile 来源于已经完成的原公开路线；当前 H 通道曾返回 tunnel_client_not_connected，故目前没有本轮正式准入或新环境观测。恢复后必须只读核实际 installed 合同与当前资源，再完成具体 route 门；不能把历史 ready 当当前 ready，不占用未知 runtime。

原 Python 门为 Linux/Python 3.12。此候选绑定历史真实 Colab /usr/bin/python3.12：8014048 B，SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a。当前实际二进制在 public entry、driver、child 都逐字核验，不匹配即停止，零科学；不安装替代解释器。

科学参数为 -B -I qualify_dyadic.py --source-root SOURCE --source-freeze SOURCE/SOURCE_FREEZE_V2.json --source-freeze-sha256 原SHA --output NEW_OUTPUT。builder 以原 q_entry 的 add_argument AST 及四项实际参数交叉核；不得用旧 Uniformization 文件名或 --freeze-sha256。原模块可从搬运后的绝对 source root 读取，但 source root 内只能有完整 67 原件。

## 2. 时间、资源与首错

单 CPU affinity，科学及运输 AS=512 MiB。科学 FSIZE=2 MiB；运输父进程仅为固定 ZIP 使用32 MiB FSIZE。科学 phase180秒、32个有界主要调用各5秒；监督在230秒触发终止，含清理的整树必须≤240秒。最早 public entry 到最终stdout flush后 monotonic 检查共285秒，provider外层300秒。解包自身≤10秒，科学启动前已耗总时间<15秒。CPU rlimit保留(280,285)，不作为墙钟替代。

完整复用已审 completion_supervisor.py 10622 B / acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048。它与外层都保留首异常及 traceback，尽力记录后续诊断/关闭/清理异常；未知 PID 不能写成已证未创建。只有实际 ECHILD 后才能检查、散列和归档科学原件。AS 不证明整树聚合内存，本任务不承诺2 GiB cgroup。

## 3. 实际接线和严格文件集合

原 fixture 工厂各一次，24输入完整二进制先保留；24次quantizer结束并封存74个 inputs/candidate 原件，才加载独立checker并调用8次原 backend.validate及8次 Work.finish。原 initializer 可以提前加载backend定义；module load不等于函数调用。0 directional_moments、0模型、0native、0新自然输入。

冻结字面名单为104正常科学文件，异常额外4件，允许最多108件。正常事件为48 candidate begin/complete +2 checker import +16 backend begin/complete =66。result_checks只读JSON/事件/原字节身份，核全部source前后、工作字段及其合计、输入/候选/后验seal和状态；不反序列二进制返回、不调用quantizer/backend、排序或算术参考。

正常科学104件之外，CHILD_GATE及两科学日志使pre-receipt共107件；RUN_RECEIPT和ARTIFACT_MANIFEST后为109件。实际任何非零退出、缺件、时限、首错或字节变化都不是科学PASS。失败/partial仍尽力保留，不能填造缺失文件或自动续算。旧prerequisite名回归采用运行端原 .json 谓词，不放宽名字域；patch历史放源码历史目录，不把非JSON塞进运行前置。

## 4. 收取和容量

科学40 MiB只涵盖原108声明文件。额外科学日志、运输控制、静态源、PACKET/public source、两份ZIP、delivery和平台日志分别计入容量，详见CAPACITY_V1_ZH.md。

固定返回 DYADIC32_EVIDENCE_00.zip、DYADIC32_EVIDENCE_01.zip、DYADIC32_DELIVERY.json。ZIP_STORED逐成员从已静止原件复制，不生成全量中间ZIP；两个分组各31MiB保守body帽，单archive≤32MiB；空组为合法22 B ZIP。所有原件留在worker，ZIP不替代原件。

最终接受还需正式provider终态、全树ECHILD、所有原文件及两ZIP成员CRC/SHA、全部实际容量、实际平台stdout/stderr字节和源前后身份。任何 passed_before_final_exit 都是暂定，不可用URI或早期Q替代完整验收。host文本128KiB与平台两流16MiB预留独立记录，实际均要收取测量。

## 5. 新源和历史范围

运输从已实际通过的 Uniformization V3 逐字父源码派生；PARENT_SOURCE_IDENTITIES绑定原14文件，history_parent保留全文，diffs保留精确修改。两原科学任务没有互相借用实际结论。运行目录中的源码标签仍保留SOURCE_ONLY历史，后续实际结果另附。

当前仅授权源码/元数据组包。原combined science gate、ROOT入口/IO/预算审和General接线peer分别保留；新result_checks窄peer及最终RUN/当前路线门未完成前，不执行候选、backend或provider。

