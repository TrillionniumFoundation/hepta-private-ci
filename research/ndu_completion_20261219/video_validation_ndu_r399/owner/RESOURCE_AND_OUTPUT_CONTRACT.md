# 视频 34 原子 saved-data owner：资源与完整留存合同

状态：SOURCE_ONLY。没有新核、生产者、模型、test、H/HIA 或旧优化器执行；新的运行根尚未创建。operation_key 为 ndu-video-validation-ndu34-282018-r399-v1。冻结 40 次导数二分上限、64 bit 向外根精度，不按结果自动提高精度或追加菜单。objective_family=global_terminal_empirical_quality；不声称现有 H36 逐槽递归 NDU 的优势。

## 1. 原件与数值边界

输入三件：ABC_RESULT.original.json（286956 B / 9ffc2534b347472c5ea64eb648d3577a837249ad1dbb1a27d1e115417ff07925）、成功收据完整八件包（339304 B / 960758aea06dd4d69806a664693739c1a779c6b9844f30def4073be71b43779c）及独立 INPUT_CONTRACT.json。原源码 V3、runner、START/ACTUAL/outer exit0 和完整双流均在收据包原字中。原首次 256 KiB 留存帽失败另在谱系保留，不冒充成功。

新 task 验八成员 pins、原 RESULT 完整字节相同、outer/child 0、超时 false、源/归档前后相同、完整双流以及固定 row order。输入只取原 A/B/c 的规范十进制分子/分母，B 已含 2；约分、512 bit 和正分母检查不使用 approximate_binary64。JSON display float 解析成字符串。原 raw 文件和包完整保留，未在新 report 中反复嵌入整个 286956/339304 B 原件。

这仅接受原运行收据与已保存曲线的字节/范围，不代表本次重新读过 5.6 MB 归档、原 producer 解释器完整身份已知，或重新验证全部 pixel 运算。未知范围在 report 明列。

## 2. 固定计算与诊断

三个模块按序：原 output_mixture_optimizer（只用 Arithmetic，不调用其旧入口）、新 video_validation_ndu、纯绑定 video_saved_task。只进入一次 run_saved_video，并在全部原件准入后进入一次 maximize_video_validation。完整返回时 34 个 admitted/accumulated/selected atoms、三次 isqrt、至多 42 个导数记录、40 个搜索记录；kernel checked Fraction 操作至多 2893。

两个 capture 的诊断使用同一个全局 candidate_weight；只求 COPY/STEP100/该候选的组均值 MSE，102 次累加、6 次除法、2 次差，共 110 checked 操作。第二个独立 Arithmetic journal 全保留，0 新根、0 再优化。每 capture 是否不退步只是诊断，不作可行性或选权过滤。若主核 INCONCLUSIVE，则候选诊断仍留存，accepted_weight 仍 None。

结果三种科学状态：COPY_PROVEN_OPTIMAL、POSITIVE_VALIDATION_NDU_IMPROVEMENT、POSITIVE_DIRECTION_INTERVAL_INCONCLUSIVE。前两使 task PASS，第三使 task/owner INCONCLUSIVE 且 child exit2；parent 如实记录非0并停止，不自动重跑。任何来源、算术、留存或生命周期异常均 FAILED。PASS 不等于真实费用已结算、机器混合已执行、部署或总体泛化通过。

## 3. 120 秒与物理门

按 root 最新的 120 秒要求，仅将原已审 owner/launcher 时间预算从 CPU10/15、alarm30、parent45 调为 CPU100/110 秒、alarm120、parent135 秒；一次 kill/reap 清理窗仍5秒。单 CPU affinity，nice>=15；AS256 MiB、FD64、CORE0、RLIMIT_FSIZE64 MiB 均保留。单 RESULT 严格8 MiB，所有 frozen 单件读取帽1 MiB，解释器 whole read32 MiB。可用磁盘地板仍256 MiB，空闲空间不是独占预留或完成保证。

三个模块及 owner/launcher、三输入共八件完整 before/use/after pin；解释器原字 before/after，freeze before/after 同针。worker 不 fork 模型或访问外部服务。正常 parent 只启动这一个隔离 -I -S -B child，未确认终态则有限 kill/reap。Popen 未返回不能记成零启动；本轮没有实际 Popen。

## 4. RESULT 完整序列化上界

原核预算给固定合法输入完整 journal（含当前失败重复引用）<4,800,000 B，统一算术有理数<4096 bit。task 增加不到300个 Fraction 出现位置：102个已解码输入、两组共102个逐行 MSE、组 sums/means/differences/weight、独立 work 当前/最后记录及重复小 answer。每个紧凑 numerator_hex/denominator_hex 条目<2150 B，增加<645000 B。

绑定元数据、34组原十进制字符串、8个 receipt pin、三次8件身份、当前输入索引及固定字段另给262144 B。保留原 owner 的首错/次错描述（每个 UTF8 prefix8192 B，JSON最坏转义<50000 B）；到 RESULT 序列化前的三模块清理、use/after 文件错误及 close secondary 最多七条，另给350000 B。合计<6057144 B<6 MiB<8 MiB，不删原子或搜索行来争取 PASS。完整 source 和原 input 作为原文件留存，report 以 pin/索引引用，避免把整个原包重复嵌入。

不可恢复的进程终止、内存/磁盘耗尽、写入/关闭失败仍可能阻止完整 RESULT。原首错不被 retention 错误覆盖；终态 summary 明确 result 完整性与次错，已有文件部分前缀不删除。RESULT 成功写出前不会声称完整。

## 5. 磁盘与双流

worker 的 stdout/stderr 是原 parent 持有的独立文件，RLIMIT_FSIZE 对每件是64 MiB，不误称两流共享帽。parent 各流完整回读上限64 MiB。正常数学成功只发一个<=262144 B summary；失败备用摘要可能另留部分前缀，不能据典型输出推全局零错误大小保证。最保守两流128 MiB + RESULT8 MiB +固定 START/transport 回执及<1 MiB输入源码，低于256 MiB地板；并发外部写入仍可能使磁盘失败。

root 应在独立 outer capture 中保留唯一调用的完整 request/dispatch/终态及 stdout/stderr，再与 parent RESULT 和 child RESULT 合并接受。仅存在 PASS JSON 或 stdout 声称 PASS 不替代真实退出码、完整双流及源/输入终态身份。
