# V4.2 测试夹具准入：实际原件和独立保存检查

desktop/1a2cb78bf4a-13a23-3158 的正常准入已经 H0，双流完整且持久。三个固定测试夹具补丁实际应用，完整 14 件源均匹配事先冻结的 after 身份；base、正常菜单、依赖锁和独立 target 未更换。

先前 TEST2 留下的两个 secret.env 文件及其父目录按字节数、SHA256、设备/inode、mode、uid/gid、link count、mtime/ctime 原始整数逐项保留。读取只验证受限原件身份，没有公开内容、删除或移动。V4.1 准入失败仍保留，未把旧键重新执行成成功。

Root 从完整十页恢复原始 tar.gz（646,607 B，SHA256 d8ffc0fe71ebc741a6c343afa9ed935caba6662de18bb10f79b7d9c8d38dde98）。另用只读 stdlib tar/gzip 程序校验全部 63 个普通文件成员、3,711,546 B 展开内容、路径唯一性和原归档前后身份；没有提取到仓库或调用候选程序。Root 的 95 项精确保存接合全部通过，纳秒整数在进入 JavaScript 时保留原始十进制字面量，避免精度截断。

子代理另留 125 项保存接合及两条读取处理错误的原始记录：一次 V8 typed array 恢复类型不符，一次把重排 JSON 当原始字节。完整 erratum 和正确读取结果同时保留；这些是读证据程序的错误，不改写候选运行或归档。

本次为实际源码准入和归档核验，Rust 测试计数为零。后续正常 helper build 正在其原 durable job desktop/1a2cb7d1e8e-13a23-31d7 中运行；core/full/fix/fmt 的后继资格以对应实际完成原件为准，不能由准入成功代填。

ORIGINAL_CONTROL_PACKETS.json 保存两个原始包的逐字内容和独立检查；ARCHIVE.original.json 的 base64 字节是原 tar.gz，无重打包。ROOT_TAR_SAVED_AUDIT.py 是独立只读程序。此前源码和授权合同在 1f3abc71a69f2a28cb31da2cf0d4b073cbabbb8a。
