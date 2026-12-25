# 真实 Rust 源码物化：实际成功

实际 H `1a2aad27db9-d253-2204f`：整数 exit 0、完整持久终态、stdout/stderr EOF 246/0；无超时或取消。源码提交 `48eaf893041ccb8ba41ab2b5e4def0924341cd2d`。

Root完整读回 RESULT 513843 B，SHA-256 ee20d226f7604390b40537cb438645dbcbb9688c399c89e894ea58dc4e9a8ca8。三个明确联网Git命令成功，第一次fetch后为1 commit/3363 tree/0 blob和tag，随后才获取选定blob；未声称事前网络字节界。

固定commit 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655 的10451文件/110200544 B实际物化，10322唯一blob经原header/type/size/hash核验；3补丁和2新模块产生10453文件完整候选树。14命令回执均为成功/双EOF/wait/ECHILD/进程组终态。主体98.096996724秒；Python读取2446964458 B/75161次、写入165982226 B/1413次，原预算未增。

编译器、Rust测试和依赖下载均尚未启动。BUILD_AUTH仅绑定已发生物化。Root完整读回的是RESULT和回执，没有另外把110MB源树逐件读进对话；完整树和四附件由已审materializer核验，附件pin在RESULT中。Rust八例、decoder/MAC、完整反事实策略覆盖仍待后续实际结果。
