# Colab SDK RECORD 有界实测

固定SDK执行一次metadata/stat检查。60个distribution、120份METADATA/RECORD、6902条RECORD均完成；metadata读1121989B，4713次stat、10272次目录打开。2526条pycache记录与23条console路径按事先声明的范围跳过。缺失、大小不符、非普通文件、I/O错误与非法metadata/RECORD均为0，120份源身份的最终复核通过。完整JSONL包含265条记录，54431B。

这排除了所检查已安装RECORD中的文件存在性/大小异常，没有验证目标内容hash、动态依赖、未安装的可选包或正常认证调用。google-colab-cli的METADATA/RECORD确实存在，版本为0.1.dev1+gd2d977949；先前查colab-cli名称不能替代该事实。

正常process终态exit0、日志完整持久、stderr0；脚本elapsed0.08064226800343022秒。最终取样user CPU0.058761秒、system CPU0.035854秒、RSS21224KiB；这些是打印最后一条前的进程取样，未声称含最终输出/退出的完整终态成本。

固定源码15574B，SHA256 39753f9d0808e198198208755bcd081f65bee1240109cfd8c3557fa5968f7358。其flags匹配-I -B -X pycache_prefix=/dev/null；不导入三方、不调用SDK/auth/provider，不读取RECORD目标内容。初始Python/site启动先于audit hook；不是OS沙箱或原子目录快照。最大预算和partial账本见源码。

Backend的dependency_missing仍未定位；本记录没有把安装清单通过写成Colab恢复，也没有派发新模型实验。工作区离线期间，完整私有原回执已另存ROG，原字节SHA和mode0600经正常file_info核对；这里仅发布源码和无凭据的metadata/stat结果。
