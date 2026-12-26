# UCI UJI Pen Characters v2：一次取得与身份观察

本包尚未执行。原 ZIP 的精确地址、bytes/SHA 尚未知；官方页面文本仅给 Download 标签和近似大小。脚本先有界保存固定 UCI 177 HTML，再只取该页唯一同域、同数据集 ZIP 一次。不猜 URL、不下载镜像、不重定向或重试。

这是身份观察阶段。observed_archive_pin 由原始字节产生，不能冒作预存 expected pin；passed 也不授权模型。Root 接受完整 H、页面、ZIP、两个 member pins 后，再冻结到 data-only converter。原255325、已有fit/cal/test和所有门保持。

复用原 PEN 下载器 85f85160326ecf60bd37c488dfe272c910553264，原成功实际 e3d1911ec66abb7eed37392b011882b2aa7f596e。同一原 H Owner、urllib默认TLS验证、禁proxy/redirect、O_NOFOLLOW/O_EXCL、source首末和写后全读/fsync。没有新进程owner。完整文件差分1 hunk +335/−147正反精确。

固定源：/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1/acquisition_source_v1/acquire_uji2.py；SHA256 b646b9c92bea457c92955edcc4dbbc4b633d2764d314a27cc50ea50541fbd73d。完整参数见 REQUEST.root.json，唯一key ndu-pen-uji2-official-acquisition-282018167c22-v1。Root先保全intent；unknown只按原身份查回，不换key或重派terminal。

取得前 acquired_v1 和 acquisition_run_v1 必须不存在。仅创建0700目录/0600白名单文件。正常保存 OFFICIAL_PAGE.html、uji2.zip、RESULT.json；失败最多另留一个原始前缀，绝不覆盖或清理。late I/O失败可能留下部分文件，应按原白名单核查。RESULT工作账是detached snapshot；stdout另记写后工作。

固定H/工作/收尾120/100/115秒、256MiB/CPU100；没有实测足够的声明。1个页面请求+最多1个ZIP请求，socket10秒。页面1MiB、ZIP8MiB，网络返回上包9437186B；requested20MiB。两个普通成员展开上包16842752B，只核完整CRC/size/EOF/SHA，不落盘提取、不解析label、不调用转换。

读尝试8/预约32MiB，正常5次、晚期失败最多6次；当前源码对应请求上包9600911 / 17989521B。写尝试4/20MiB，正常/失败上包9568256 / 17956865B；RESULT128KiB、fsync最多10。父读帽8MiB、写帽4MiB/3次、RESULT64KiB，本次必要差量全部显列。不是TLS/模块/内核总syscall实测。

先有界EOCD再ZipFile：2 entries、无split/ZIP64、目录≤8192B；准确两名普通未加密stored/deflated成员、无数据重叠。非法布局失败保留，不自动修改门。时间、内存、页面布局均未实际验证。

Root验收必须包括原H完整终态/双EOF、完整RESULT和三个正常输出、source首末相同、无cleanup error、页面到ZIP唯一链接、两个成员完整pins。早期passed不抵晚期失败。正常不得有partial，转换/模型/fit/选样皆0。

一级来源：https://archive.ics.uci.edu/dataset/177/uji%2Bpen%2Bcharacters%2Bversion%2B2；UCI177 / DOI10.24432/C5FG8S，Prat, Castro, Llorens, Marzal & Vilar (2008)，CC BY4.0。https://creativecommons.org/licenses/by/4.0/ 。来源独立不等于统计独立或新HEADS效果已通过。
