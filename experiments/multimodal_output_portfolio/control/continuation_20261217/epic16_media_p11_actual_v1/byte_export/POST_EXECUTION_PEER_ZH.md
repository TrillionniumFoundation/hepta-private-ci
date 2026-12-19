# P v11 原字导出器：执行后独立源码复核

本稿是执行后静态复核；ROOT 已通报 job1a28cef4bfe-774e-78b4 成功、66文件/30parts。本审阅者未读取该新终态或part正文，不将通报当作独立原件验收。
源码未执行、未导入、未AST；没有H调用、媒体解码、网络正文下载或Git ref操作。

## 固定范围与结论

SOURCE：13cb066d12ac8d520c4671c995b81c7ea61b5093，279行/11,504 B，SHA256 16bed2ebae2a40cbaa232fc3f831cacccc842a88cff6a4a30c26d75f3f7a4b1f。
INPUT：9fab0ed01647c01030b74635b6f4c0f3b4caafc8；PROCESS：b9af2a5872ba332d7138458cb65baeadd68d28f9。
CREATE：5e8c01fbd261eb39ead0de835fdbc877bf1c75c0；协议：ea51c25d54657a49c15bad7b2c69c45c9f57b6ab。
上述源码与协议全文读；请求完整JSON与CREATE原base64逐字核，未见此纯数据范围的静态阻断。

## 原件与入口

独立取回ROOT剩余清单9081f831aff4f73aca9aa214b391c1f15c6da926和P result426be53f88f6fddd68de196095832cdc64c5a37b。
66条name/bytes/SHA按原次序逐项相同，总1,081,176 B；不是从文件名推测身份。
PROCESS.stdin逐字等INPUT（11,156 B），source/input SHA门及CREATE正文逐字相同；四个CREATE字段含expected_version=absent。
普通desktop /usr/bin/python3，-I -S -B -u，60s/256MiB/CPU100/nice5保持。源码自身不声称另外实施RLIMIT或完整系统stdlib身份。

## 字节与边界

根目录和每层子目录以dirfd/O_DIRECTORY/O_NOFOLLOW打开；文件先lstat，要求普通文件/nlink1/预定长度，再O_NOFOLLOW打开。
七字段lstat/open-fstat/末fstat/lstat版本相等及完整SHA通过后才发base64；纳秒整数保十进制字符串。
这给各文件一次读取的观察一致性，不给跨文件原子快照、未来lease或物理extra-file不存在证明，源码对此明确为false/null。
1MiB单输入、8MiB总输入、≤512唯一文件；固定本次输入远在此域内。
JSONL按file_index/offset/bytes/base64分片；take≤32768；base64四字符分组计算使实际line≤可用part空间。
每part≤49152 B，≤256part；所有写前预占包含失败partial，parts+manifest≤12MiB，manifest≤262144 B；新目录/文件均create-only。
完整输出readback验证当前字节，无fsync或掉电耐久声明。没有修改输入root、science import、模型、codec、子进程或HTTP。

## 异常与时间

内部50秒alarm/checkpoint，加外层60秒；finally撤alarm后出版仍靠外层限时。
成功/失败parts和partial保留；BUFFER未flush或partial不完整时不当作已接齐原文件。
文件readback末仍调用deadline检查，所以超时后的manifest写入也可能失败：可以留下不可接受的manifest或没有manifest，终态code2保出版失败。
单看留存manifest.complete或R.files数不能验收；必须联合正常H终态、terminal summary、manifest自身身份与全部part原字。
源码可能在写好manifest后因deadline/readback失败而留complete=true文本，协议已要求拒绝这种不完整出版结果；不能把它当科学成功。
CPU/wall快照先于最后出版，不是完整最终进程成本；H真实终态另保。

## 本复核边界

配套checks为10组纯数据/身份检查，含66条实际P result对应；未运行JSONL导出或重构新part。
最大4part正常UTF8批读是接收请求安排，不改变owner retention容量，也不证明当前有效剩余额度。
原P result表明decoded_contexts=16/encoder_forwards=0/accepted=false；本导出不能改写这些范围。
ROOT还需按协议核实际30part、无缺口/重叠/多余行、最终66文件SHA，再与原86件组成152原件。
没有以此复核宣布E64、bank、训练、自然语义质量或只读lease已通过。
