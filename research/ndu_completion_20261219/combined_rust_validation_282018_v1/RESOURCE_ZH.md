# 新完整组合门的资源与观察范围

本profile覆盖6个正常TEST、FIX、FMT，不沿用V7单一TEST的40分钟总额。
- GitHub正常ubuntu-24.04单job最大360分钟；工作总钟19800秒从工具安装前开始，预留artifact上传。
- 子命令期限取CONFIG单阶段上限与同一剩余总钟的较小者；各阶段最大值相加不能当可同时消耗预算。
- Rust1.96.0、just1.51.0、正常full-CI nextest0.9.111；build jobs=2，仅构建并发配置，normal nextest并发/过滤/retries不改。
- per-process RLIMIT_AS=8GiB、CPU=相应command秒数(+5 hard)、nice15和原PDEATHSIG保留；不等同8GiB总机/cgroup。
- 真正新target文件系统每phase前后available>=16GiB；无其它任务目录清理。runner实际内存/磁盘写入原记录。
- 单runtime二进制<=2GiB，5个实际Cargo artifact逐字hash。可正常重建但变化明确留证。
- stream合计192MiB；Evidence合计512MiB，最后16MiB保留给RESULT。成功必须全部记录无latch错误。
- 原JUnit每文件16MiB，各TEST独立文件；新目标原字182901B，最多19次snapshot约3.32MiB。
- 原fixture archive<=24MiB、解包<=40MiB、单件16MiB、失败前缀<=32MiB；producer次数/成员不变。
- FIX目录catalog<=4096项、最多128额外文件、额外原件/每snapshot<=8MiB，单源<=1MiB；不越过五crate。
- 原index每件<=16MiB，按真实SHA去重；每次snapshot全量diff/status保留。后续额外未预期变化可使总Evidence拒绝。
- 新command cap192：最宽结构172（19snapshot*7+BASE额外index1+marker4+version15+format3+catalog1+fixture1+metadata1+4build+8phase+1before batch）；不是实际执行计数。
- 完成路径合理上界分账：stream192 + 六JUnit96 + fixture24 + 一index16 + 目标4 + 三次额外snapshot24 + metadata/原before/最终余量；512MiB是共享硬帽，不承诺任意异常巨大文本均能完整落盘。
- 原cleanup5秒、失败保全60秒；总外层GitHub360分钟。deadline/资源/写入失败原首错留存并停止后门，不做外层重试。
- 这不保证任意冷构建能在该预算内完成；真实失败即FAIL/INCOMPLETE，不缩菜单或升级历史PASS。

GitHub官方job上限来源：https://docs.github.com/en/actions/reference/limits 。页面明确GitHub-hosted单job6小时；它不提供本次环境CPU/磁盘准入事实，后者只由actual观察。
