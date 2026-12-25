# 固定 36 文件字节物化器 v2

## 范围与父源

本包只把已冻结的 single-path v2 的 36 份 UTF-8 文本写到固定目录；不解析候选 Python/JSON，不 import、compile 或执行候选。stdlib 只解析本包 bundle 与其中的原 MATERIALIZATION_MAP 元数据，以核对名称、顺序、目的路径、字节数和 SHA。无模型、AD、LP、资格案例或真实权重求值。

父文件是 fixed32 materialize_sources.py，blob d47400df0a6cfb9407bf97558e26f600a4b9aaa3，13622 B，SHA256 387f6cf03e8000e42da54d31ef28f5d9185da32a0e1cb37856c17f555d7fb467。新文件 14670 B，相对父源 10 hunks、+41/−27；正向及逆向逐字重构均相等。read、stamp、close、directory、sync_directory 原函数逐字保留。旧 v1、已冻结非零 v2 的全部科学源码与预算不改。

完整原 map blob 183effcf8ece734ec2d237882b7ffc64384c2795（13948 B，SHA256 2076af71acf07efefbb406ab7e349244685b138df8a8b16584a03472be768fd0）作为原文装入 bundle。36 份文本共 360588 B，每份对原 map 的 bytes/SHA/blob/目的路径逐项相接；其新 map 使用 count/name/逐项 mode，消费者仅作这个字段投影。最大成员 64682 B，低于原 65536 B 单件帽。

## 固定路径与两份准备输入

根目录为 /home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1。Root 只在 source_prepare_v2 创建 materialize_sources.py 和 SOURCE_BUNDLE.json 两件准备输入，合计 416443 B，并完整读回；ROOT/PREP 由 Root 正常建立。解释器另为固定 /usr/bin/python3.14，7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。

程序自行 create-only 建立 qualification_source_v2 与 source_prepare_result_v2，两目录不得预建。所有文件 O_EXCL|O_NOFOLLOW 创建为 0600，目录请求 0700；既存名、非普通文件、链接、非规范路径、不同源字节或九字段 metadata 变化均拒绝。保留原 namespace/时序检查范围，不把前后 stat 称为任意并发写入下的原子事务。

材料目录只含这 36 件；不创建 AUTH_qualification_v2.json 或 qualification_v2，不派发后续 16 例。materialization 的成功不是资格、真实权重对照或模型输出成功。

## 固定预算及差量

H60 s / work45 s / final55 s、128 MiB / CPU100，32 MiB 完整读预约、256 read calls、128 write calls、8 directory fsync 均不变。target 32→36，322741→360588 B；write attempt 35→39，inventory 32→36。

两份准备文件及解释器各首末一次共 6 读；36 件立即读回与末次读回共 72 读；故 RESULT 前 78 读，RESULT/MANIFEST 两次读回后恰 80，仍为原 read-open 帽。完整读预约上界为 2×(14670+401773+7477160)+2×360588+1048576+256+80 = 17557294 B，其中每个打开的 1 B 是 EOF/增长哨兵。正常无短读时 160 read calls；发生短读继续受 256 帽限制，不保证可用尽任意短读序列。

80 只计 read opens。正常另有 38 个 write opens、4 个 directory opens，共 122 次这三类打开。单独硬帽为 80+39+8=127；不把 80 写成全打开总帽。

源文件总写 360588 B，RESULT≤1 MiB，MANIFEST≤256 B，正常总写上界 1409420 B。原总写 2 MiB 内，正常路径先限制在 1572864 B，预留 524288 B 给唯一失败尾部；失败文件≤524288 B。正常加失败最多 1933708 B，仍比 2 MiB 少 163444 B。正常 38 次创建，第 39 次仅作失败文件；每个实际 write 请求都在剩余 128 calls 内预约。

## 正常终态与晚期失败

RESULT 保存首次错误、所有 final_errors、首末来源/36 目标完整 pins 和九字段 metadata，以及 IO_before_RESULT。正常 RESULT、MANIFEST 都完整读回；TARGET/ROOT 与 OUTPUT/ROOT 分两次 fsync，共 4 次。最终 stdout flush 后仍检查 final55。Root 必须同时验 H 整数 0、完整持久终态/双 EOF、RESULT.passed 和 36 项首末相等；不能用已保存 passed=true 覆盖后来发生的 H1。

若报告写入、报告读回、目录同步、最终 deadline 或 stdout 后门失败，首次错误和旧正常报告都保留，退出非零，不回滚/删除/重键。FINALIZATION_FAILED.json 只在原剩余预算内尽力 create/write/fsync，明确 failure_file_verified=false、failure_file_readback=not_attempted_emergency_write_only；不发第 81 个 read open。Root 后续必须独立全文读取才能认证该失败文件。失败对象保存 IO_before_FAILURE；stdout 的 terminal_io 计入后续实际尝试，不伪造文件自身已经读回。

新增失败文件和 OUTPUT/ROOT 同步最多把正常目录同步 4 次变为 6 次，仍受 8 帽。若 55 秒已到、write calls 已尽、失败 JSON 超过 512 KiB 或磁盘操作失败，失败文件可能不存在或不完整，保持 H1/部分原件及 stdout；预留字节不承诺能绕过这些其他帽。没有扩大 deadline 或 I/O 配额。

## 未执行状态与交付

本包当前仅完成 Git 不可变文本写入、全文回读、精确父差分和会话 JS 的预算整数核对。没有 H、宿主写、候选 parse/import/exec、资格重放或实际物化。REQUEST.proposed.json 中实际 H 为 null；Root 审阅后独占单次派发。固定同一个 request/key 的结果与全部部分输出都应保留。
