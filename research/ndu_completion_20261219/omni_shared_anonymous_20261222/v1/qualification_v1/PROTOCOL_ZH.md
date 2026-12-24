# shared-anonymous 有限本地资格预声明

本组 SOURCE ONLY。只验证固定分类器、父整合方法的日志异常路径和同进程小映射机制；不运行 Torch/NumPy/模型/云/网络，不复现旧科学任务。

## 固定工作量

共28 cases、38 named checks：24纯字段例每例1检查（2接受、22精确规则拒绝）；3整合方法例每例2检查；1真实小映射例8检查。成功时恰2次owned mmap，申请2 MiB+4 KiB=2,101,248 B。不得动态增加case或在失败后换key重跑。

24纯例含精确名称、x/private/readonly、offset、不同dev、零/越界inode、地址/长度/单段上界、前后dev/inode/执行位变化、两次link、链接类型、参照范围/dev/link、非ASCII数字。它们使用合成metadata，不能被记成旧provider五行已取得map_files证据。

3整合例通过AST仅抽取本候选 _observe_shared_anonymous 原方法，使用固定fake Reference/read及受控日志失败：全成功；校验失败且末尾日志失败（首错不被覆盖）；仅末尾日志失败（必须失败）。不import完整loaded_closure或其它生产依赖。

真实例只创建一个2 MiB共享匿名样本与一个4 KiB固定参照，读自身/proc/self/maps及对应map_files readlink/lstat，存三份完整raw和实际metadata，finally关闭自有映射。若host不支持、权限拒绝、范围变化或超时，实际资格失败；不请求提权、不启用新provider、不改schema去适配。

## 入口与身份

root须先发布源码，封 QUALIFICATION_FREEZE.json：
schema=hepta.shared-anonymous.qualification-freeze.v1；
python={version:[实际三段版本],executable:实际resolved绝对路径}；
sources={shared_anonymous,loaded_closure,check_shared_anonymous: 三个绝对路径}；
files={三源、解释器及本次实际标准库/ctypes/mmap运行依赖绝对路径:{bytes,sha256}}。

入口使用原样 -I -S -B -X pycache_prefix=新空owned目录，check_shared_anonymous.py --freeze 已封文件 --out 新不存在目录。源/解释器/运行依赖在首次候选import前及最终再逐字核，freeze也再核；没有对应实际身份时不可派发。

拟H 60s / 256MiB / CPU100 / 单进程，内部45s；正常H保存真实起止、退出和双EOF。这里只是预声明预算，不是已执行成绩；root可在派发前固定actual request，但不得静默沿用云任务预算。

输出单件≤8MiB、总≤32MiB，真实字节计入。保存全部28结果、首错/最终身份错误、3原始maps、LIVE_METADATA、MANIFEST；任何写入/读取/关闭错误保留partial并返回非0。实际H终态与本程序passed必须同时成立。

受测Reference会导入ctypes/mmap，标准库初始化内部行为不被写成零native。完整checkpoint载入、科学输入解码、权重操作、RNG采样、模型ABI调用均为0。本资格通过也不等于provider kernel和五条历史mapping已经通过。
