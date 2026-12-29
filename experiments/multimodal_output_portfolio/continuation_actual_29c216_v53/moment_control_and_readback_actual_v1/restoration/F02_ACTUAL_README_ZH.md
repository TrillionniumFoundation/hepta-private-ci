# F02 原归档确定性恢复：实际原件完整回读

## 实际结论

根唯一启动的 `1a2c2cb41a5-49c7-18558` 在 desktop 实际 succeeded、exit 0、完整且 durable，stdout 1,213 字节、stderr 0。程序保存的 elapsed 为 5.019560996996006 秒。完整证据位于本目录；原封套和 `content[].text` 分别保存在 `tool_originals/`，本地 JSON 关系核验使用 Python 整数解析。

这是对已确认缺失的 F02 外层 ZIP 的确定性再现。恢复器使用冻结 V5 原 `ep_entry` 封包规则：69 份保存正文、原排序、原 `FILE_MANIFEST.json` 正文最后写入、ZIP_STORED、固定 ZipInfo 时间与模式。整档首先在内存重建，完整长度和 SHA 必须等于历史 F02 normal/receipt 指定值，之后才 O_EXCL 创建唯一缺失路径。没有从备份中找到原 ZIP，也没有运行 forward、模型、native、数学或 codec。

新文件为：

`/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v5/unit_02/forward_once_v1.original.zip`

其完整身份为 22,984,436 字节，SHA256 `a1e18e9f9a72a95aa48c270e833a3b85c9230721ae27708df97d6254503f4e3d`。新 inode 为 3,965,671，uid/gid 为 1000，模式为仅所有者读写的 regular 0600；原文件和目录权限未修改。写入后文件及父目录 fsync，整档再读回。恢复前后 168 份原正文、21 份外部元数据的完整字节、EOF 和 token 均一致，F03 与 preparation 原档不变，仅原父目录新增这个文件名。0 覆盖、0 删除、0 新建目录。

## 运输与独立保存字节核验

读取操作共 11 次：1 次 status、1 次 logs、2 次 file_info、7 次 binary_read，其中 6 片为归档，1 次为 receipt。没有 H process_start，也没有恢复器或 reader 的重复执行。

归档采用 file_info 的固定 version `2067:42781630:340942:1798564435812548296:1798564435812548296` 连续读取，6 片、最后一片 13,262 字节，整档 340,942 字节 / SHA256 `b99b34b8375a101f0e1a8ef6c1efa0d5609a04ba45105b5cb9713e0fecb1b2ee`。

`WHOLE_READBACK.json` 记录完整 14 个安全唯一成员、796,392 展开字节、全部 SHA/CRC/EOF、无尾随数据、13 个 FILE_INDEX 行。嵌入 39 成员恢复器源包与冻结 88907 原包逐字相同，嵌入 V5 54 成员也完整核对。SOURCE_BEFORE/SOURCE_AFTER 同字；原 normal、START、终态、完整 stdout 与独立 receipt 逐项关联到同一实际 job。

关键文件：

| 原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| files/ORIGINALS.zip | 340942 | b99b34b8375a101f0e1a8ef6c1efa0d5609a04ba45105b5cb9713e0fecb1b2ee |
| files/RECEIPT.json | 1213 | 9602f547d6a943e590ad75f4969edd8ddfd1b21abd1b899b01bb7d9c5b1dc344 |
| whole_originals/RESULT.json | 27870 | e39a2d164dd970b3835dcaa9b371c9898e004fa43608ba3e8f0ddda14a7ed76e |
| WHOLE_READBACK.json | 6628 | 92a31a08aecc3468660596be4e213a61d8dcee0aebf049e8f74cc2abb22c07d7 |

## 准入边界

恢复实际通过，不给新的 deep reader 或 B 科学实验签发 PASS。原 3367、85917、185deb 失败源、normal、结果及完整失败档均保留。新 deep v1r3 另用 create-only ROOT/key，其 F/299/normal/frame-record-ACK 谓词与预算不变，实际结果尚为空。该 reader 必须重新读取恢复后的整档及原帧/ACK，不能用本恢复 receipt 替代。

本地完整取回的是 14 成员恢复证据档；没有再通过 H 下载 22.98 MB 新 F02 ZIP。恢复器实际已全读它并保存原件关系，下一 deep 实际负责原科学归档关系。本报告属于保存原件核验，不是根独立签署的 root admission。
