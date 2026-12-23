# USPS 冻结候选：核心数值原件归档

## 原实际结果

原作业 H1a2a491e5af-d253-1595b 已实际 succeeded / exit 0，非 timeout，完整、持久、terminal confirmed；stdout 908 B、stderr 0 B、双 EOF。
实际 child exit 0 表示固定评价流程完成，不表示候选被接受。三个 seed 各评价同一固定 2007 个 USPS 输入。
原 source publication 为 abdc5f93e42e3a4b8b50c5a6cf65097cdeadd975。
这是对已有冻结候选的域评价，不在该域重新拟合或择优。原 SUMMARY 明确没有 population improvement 证明。

| seed | 固定域接受 | mean conditional CE 严格上升 | mean quality 不降 | mean pixel error 不升 | adopted |
|---:|---|---|---|---|---|
| 7103 | false | false | false | false | false |
| 8207 | false | false | false | false | false |
| 9301 | false | false | false | false | false |

全部三个保存的 mean conditional CE 增益区间上端均为负。此处保留原条件均值目标，不由它推断跨输入混合的 root CE。

| seed | CE 上界为负的输入数 | quality 下降数 | pixel error 上升数 | reward 下降数 | MAC 增加数 |
|---:|---:|---:|---:|---:|---:|
| 7103 | 1783 | 1954 | 1964 | 1950 | 0 |
| 8207 | 1773 | 1964 | 1968 | 1962 | 0 |
| 9301 | 1805 | 1961 | 1960 | 1959 | 0 |

以上直接抄录原 SUMMARY 的判断与计数；完整负行索引、全部数值和区间保留在归档，没有筛去失败 seed 或负项。总 adopted 为 0。

## 归档内容与边界

CORE_NUMERICAL_RESULTS.tar.xz 恰含 INPUT_BINDINGS.json 固定的 13 个原件及原 run_v1/MANIFEST.json，共 14 个普通成员。
13 件原件为 10 个 JSON 与 3 个 CE_INTERVALS.jsonl.gz，合计 6504474 B；加完整原 manifest 50629 B，共 6555103 B 未压缩成员字节。
原 manifest 列 400 个文件；加 manifest 自身为原完整 run 的 401 件 / 1422364806 B。
本包是核心数值原件，不是完整 1.4 GB 原数据备份；其余数组/逐路 trace 留在原 ROG run_v1，不入本归档，不删改。
FULL_RUN_MANIFEST.json 是原 run_v1/MANIFEST.json 逐字副本；本次仅重新核13原件+manifest，不冒称再次散列其余387文件。
CORE_ARCHIVE_MANIFEST.json 给出全部14成员路径、size/SHA256/Git blob，以及归档身份；INPUT_BINDINGS.json 保留原绑定全文。
tar 按字典序写普通文件，mode0600、uid/gid/mtime为0、uname/gname空，USTAR；XZ固定preset6/CRC64。压缩无损，完整逐成员回读比较。
本次只做字节读取/散列/压缩与既有JSON字段摘录，不解码NPZ、不解压三个输入gz、不重算CE、不运行模型或资格。

## 原费用与本次交付

原 collector 已记录：12042/12042 attempts完成，4624128 Dense调用返回并验证，1697922 q+节点完成，总 returned MAC 7784334144。
其中 generator MAC 7368162624、actor MAC 416171520；原 closed-artifacts wall 911650443535 ns、CPU60936503528 ns。
该时段是collector入口至完成RESULT/MANIFEST与最终hash inventory；stdout及H终态随后，不当作纯模型耗时。
ACTUAL_TOOL_PROJECTION.json 保留原真实状态与完整双流，省略private launch nonce。本次字节归档费用单独记录，不加入旧科学计数。

上述 60.936503528 秒 CPU 仅属于 collector 父进程，不包含科学子进程；科学 RESULT 写入前记录的 CPU 为 841.768981016 秒、墙钟为 845.663530391 秒。两级墙钟窗口重叠，不相加；核心归档包含各自完整原记录。
