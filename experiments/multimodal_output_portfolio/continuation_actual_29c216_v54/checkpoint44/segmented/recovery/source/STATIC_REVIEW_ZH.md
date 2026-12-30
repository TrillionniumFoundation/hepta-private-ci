# 作者交叉自核：固定安装失败到独立恢复

本记录是本载体作者的完整源码静读和元数据核对，不能冒称独立同行或根的准入。根仍需读完整 RECOVER_SOURCE.py 与 normal。

## 已核输入关系

原 14 件保存原文共 406,283 字节，包含完整 original normal、start、3 个 status、6 页 logs、完整 stdout/stderr 和根的 failure observation。新 stdin 只作完整 base64 运输。六页 bytes_hex 按原 offset 连接为完整 89,716 字节 stdout；每页 text 对应同一 UTF-8 字节，不以 JavaScript 解析再生成 u64。

原 frozen installer 的完整 14,915 字节已阅读。其写文件步骤是 write → fchmod → fsync → close → durable_written.append；failed receipt 在同一列表追加自身前已经序列化。这个顺序支持精确的 563 + 可选第 564 件合同，不能从 stdout 的 564 直接宣称 source 已有 564 件。

本地原 source ZIP 整 SHA、657 成员 CRC/SHA/EOF、manifest、211 AST 和所有 source 字节对照完成。这些是源字节/结构检查，不是所有 211 模块的全语义同行审阅，更没有执行它们。

## 固定剩余上界

| 项目 | 有限上界 |
|---|---:|
| 必须原字保留的 source 文件 | 563 |
| 唯一允许额外已存在的文件 | 1 个 0 字节、0444 正规文件 |
| 新 source 文件 | 94 |
| 新 source 正文字节 | 810,327 |
| 新 source 目录 | 9 |
| 最终 source 目录 | 119 |
| 新发布的原 source ZIP | 6,738,657 字节 |
| source 目标新增正文合计 | 7,548,984 字节 |
| 完整 evidence 正文 | 16 MiB / 40 件 |
| evidence ZIP | 32 MiB |
| 外部 receipt | 1 MiB |

合计显式新文件正文帽为 58,929,208 字节，最多 137 个新文件、11 个新目录。128 MiB / 256 inode 是本恢复的独立入口余量，不是原科学的 96 GiB / 双卷门，也不是对任意文件系统分配开销的定理。

## 控制与关闭静读

逐个已有对象均走 lstat/无符号链接/fd fstat/完整 EOF/前后 token；整树枚举在固定成员集与有界 entry 数内，目录和数据权限单列。所有 target file write 使用 O_EXCL，source 额度和 evidence 额度先登记不退款。没有 unlink、rename、旧文件 fchmod、目录清理、重试或源码函数导入路径。

`work_stop` 先建立唯一 close 截止，再抛 TimeoutError；关闭 handler 直接 `os._exit(124)`，不能被异常保全的 except 吞掉。未知旧作业状态不在准入路径中：本载体只接受保存的完整终态 failed 作业，且原 failed receipt 必须当前仍逐字存在。

成功条件包括全部源成员双读、原 staging 和 link 不变、新 source ZIP 原字发布、证据 ZIP 完整回读和新 receipt 成功。若源已补完但证据关闭失败，整体仍 exit 1；这不自动换成“恢复通过”。

## 未执行、待根审阅

未调用本载体函数；未远端读取 optional 空文件的当前 mode；未创建恢复输出或修改原目标。恢复 receipt、新 source 安装准入、byte interop、科学入口全部未知。新 root flags 保持 false。不得据这份源静读改变原 install 的 failed 状态。
