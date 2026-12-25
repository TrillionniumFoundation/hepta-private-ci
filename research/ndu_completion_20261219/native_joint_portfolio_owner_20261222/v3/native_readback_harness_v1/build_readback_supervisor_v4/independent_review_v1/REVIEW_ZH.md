# Native builder v3 独立静态审阅

## 判定与范围

原 v2 单命令末尾截止点缺口 B1 已由 v3 正确补齐；另有确定的阶段收尾截止点缺口 B2，不能据本稿判定 v3 完整阶段预算门已经闭合。根代理已接收 B2，拟另行 v4 修订；本审阅不改 v3 或 v6 原件。

全文读取 v3 五个执行模块、协议、来源绑定、预算、请求、冻结脚本、变更说明与 v2→v3 patch；同时读取固定 v6 bounded_process.py、supervisor.py 和其 manifest。最终再读 v3 全 14 文件与两借用模块，均与固定 SHA 相等。仅文稿/字符串比较和正常 H 文件读取；0 Cargo、0 Native、0 旧测试、0 候选导入、0 模拟超时执行、0 权限/Git 操作。

v3 SOURCE_MANIFEST：2119 B，SHA256 a4270aa982027a8528e83f88d9383f830016b4f13496219e61557e57c4fc3180。
固定 v6 SOURCE_MANIFEST：3747 B，SHA256 a567d51fd6c3cf83b20b4650a2a4e2b5f9abeb1da7f4c5daccc61abca8ee550b。

## B1：单命令成功门已闭合

v6 bounded_process.final_command_check 在 child wait、两个日志流 flush/fsync/close、日志完整字节 identity 之后执行。它先捕获 guard.check 异常，再取同一 checked_monotonic，对 command 与 program 的时间差分别用严格小于上限判定；等于上限也拒绝。原 returncode 不改，原 stop_reason 优先保留，最终超时另记 timed_out。

readback_process.py 由同一固定 v6 command 主体经六个确定的文本替换导出，独立字符串重构全文件相等。差别仅固定 stdin 文件、逐流 128 KiB 上限、对应错误名、stdin 预留身份和 child_created；最终 helper 没有较弱的第二实现。

control_common 的 metadata receipt 与 Git、build 的 Cargo、seal 的所有实际 build 命令、readback 的 Native 命令均显式要求 final_postcondition.passed=true 和 timed_out=false。readback 另外要求 stderr 原字节为空。命令 RESULT 写入按协议另计阶段费用，不算作该 helper 时点之前的命令窗口。

因此旧 v2 “最后 EOF/wait 跨过每例 10 s 而仍 succeeded=true”的具体路径已被拒绝。此结论是源码逻辑判断，不声称已执行任何晚返回案例。

## B2：阶段最后 scan / report 仍能跨过程序截止点

固定 v6 Guard.scan 的第 52–53 行只在入口调用 check。其后 os.walk/lstat 可耗时，完成后只记 now、采样计数与存储界限，没有出口时间检查。

v3 build.py 第 55 行调用最终 scan，第 56–61 行形成成功候选，第 64–72 行直接形成成功 RESULT、fsync、stdout flush 并返回 0；没有新的 guard.check。
v3 readback.py 第 82 行最终 scan，第 91–100 行直接形成 succeeded、写 RESULT、flush 并返回 0；也没有新的 guard.check。

一个纯控制流反例是：最后一次命令全部在期限内；readback 的最终 scan 在程序 89.999 s 时进入，90.1 s 返回，后续报告仍可在外层 H 120 s 之前成功。于是每个命令的新 postcondition 都是真，阶段 RESULT 与 H 也可为成功，但声明的程序 90 s 已越界。build 的 290/890 s 程序界限与外层 300/900 s 同样有此间隙。这里未执行这个反例。

编译 seal 复核命令 postcondition 和 H 终态，但未拒绝这种阶段自身越界。外层 H 的更宽时间界限不能代替内部阶段界限。RESULT 中 usage 只是观测字段，当前消费者没有将该阶段时间转为拒绝门。

## 必要最小修订建议

1. 在最后 scan 返回之后、构造成功 candidate/report 之前，再核同一 guard，保证 scan 的尾段纳入阶段准入。
2. 在 RESULT fsync 与 stdout flush 完成之后、返回 0 之前，再核同一阶段 guard；如果此时越界，保留已写原件并真实非零返回。外层 H 与阶段 RESULT 必须共同通过，不能由此前写入的 succeeded 字段替代真实非零。
3. 保留原第一异常；若错误报告本身失败或阶段最终超时，只另记次生事实，不覆盖旧失败。锁仍持有到该最终返回/异常路径。无需新增子进程、测试集合、数值实现、时限或权限。
4. v6 已运行/运行中的 metadata 原件保持原状，不为这个 builder 修订重跑 metadata；若未来解释其阶段期限，也须区分原采样门和真实最终时间证据。

## 其余复核

OWNER 由 build/readback 外层 finally 释放，覆盖 RESULT fsync 与摘要 flush；seal 同样覆盖最终 receipt 写入与 flush。open_phase 只有本次确实新建日志目录时才写 SETUP_FAILURE，不向已有阶段目录补写。

source_and_auth 绑定 v6 精确 manifest、逐文件身份、三个实际阶段 H 投影与 RESULT、精确命令集合及日志 EOF/SHA。旧 v5 失败不能被接纳。build_state_id 要求 core 六例及外层 H 已成功；正确范围是 core 六例加 state 六例。

每次 Native 首错之后不再启动后续案例，保留 failed / not_run_due_prior_failure；input_command 未返回时保留 requested_outcome_pending，未把未知启动结果当零次。compile receipt 须另经实际 H 终态封存，receipt/binary/锁/原 Native 来源首末核对保持。

未发现上述已读范围内其他确定的 v2→v3 接线错误。本稿不证明编译必成功、不证明 Native 浮点误差界、selector、实际模型/四模态 backend 或一般递归 NDU 完成。
