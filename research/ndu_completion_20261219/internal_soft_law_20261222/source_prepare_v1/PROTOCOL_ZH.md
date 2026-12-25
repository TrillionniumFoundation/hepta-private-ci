# 固定三十二件的一次批量物化

本包仅把最终原 map 的三十二件 UTF8 文本写入 execution_source_v1；原四十三件外层交付及冻结十九件均不修改。
SOURCE_BUNDLE.json 含原 MATERIALIZATION_MAP.json 的完整原文与 pin，以及按原顺序的三十二份原文、relative、bytes、SHA256、Git blob。
bundle 的三十二份内容共 322741 B；原 map 文本与每份 payload 均由纯字节核验，未解析或执行候选 Python。
materialize_sources.py 只使用 Python3.14 stdlib；它自身与 bundle 是 source_prepare_v1 的仅有两个准备输入。
报告保存到独立 source_prepare_result_v1；execution_source_v1 不放报告或准备文件。

Root 只需正常 create-only 建 source_prepare_v1 的这两个输入并核完整 bytes/SHA。
不要预建 execution_source_v1 或 source_prepare_result_v1：程序对两目录均 exist_ok=false；已有目录、普通文件或链接都导致非零，原状态保留。
SOURCE_BUNDLE 的 whole SHA 写死于脚本；脚本自身 bytes/SHA 由唯一固定请求参数绑定。
原 map 的完整 SHA 也写死，三十二名称、每条目的 destination/bytes/SHA/blob、完整 UTF8 内容逐件核对后才开始目标目录创建。
目标写入只接受固定名单，使用 O_EXCL|O_NOFOLLOW、0600，目录0700；任何已有成员不覆盖。
各文件完成写入与 fsync 后全文读回，再作全部已完成文件的末次全文/metadata 校验。
完整目录最多枚举三十二项，拒绝额外名称、链接、子目录、特殊文件或缺件。没有递归扫描。
源脚本、bundle 和固定解释器均首末全 SHA 和稳定 metadata 相等；metadata 不包含会因读取自然改变的 atime。
目标目录数据和父目录使用有界 fsync；这不声称抵抗任意同时外部修改的原子快照。

单次请求：/usr/bin/python3.14 -I -S -B，H60s/程序工作45s/终末55s、128MiB、CPU100。
显式读账80 opens/256 os.read/32MiB，所有读调用在调用前核剩余预算及 deadline；单输入最大8MiB。
写账35次创建尝试/128 os.write/2MiB，单源成员64KiB、单报告1MiB；最多8个目录 fsync open。
正常有32个执行文件加2个报告；完整原件的首末读取在报告前为16337672 B预约，低于32MiB。
两个准备输入共368900 B，原解释器7477160 B。正常70个数据读取，含两报告读回后72个；短读/短写仍受实际调用帽约束。
既不导入、compile、exec 三十二源码，也不运行模型、LP、资格或快照。

首错、每个创建尝试、成功文件原件pin与metadata、已返回读取前缀、实际读写费用、末次差异和收尾错误分别保存。
任一部分失败不删除已建目录/文件，不覆盖，不自动重试，不把已写前缀当完整成功。
RESULT.json 与 MANIFEST.json 均 create-only、fsync、整原字节回读；晚期错误另尝试保存 FINALIZATION_FAILED.json，并返回非零。
若输出目录本身已存在或无法创建，无法安全另写该目录，此时保留原目录并由真实H stderr/exit记录失败。
Root 仅在实际H零、完整双EOF和RESULT各门全闭合，并回读完整新source之后，继续已冻结的 qualification/capture 请求。
本包没有作者H、宿主写、ref操作、候选Python执行或模型执行；实际材料化状态仍null。
