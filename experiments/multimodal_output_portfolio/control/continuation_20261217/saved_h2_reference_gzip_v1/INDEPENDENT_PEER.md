# 固定 H2 JSONL gzip 纯数据传输独立窄审

结论：在下面已读范围内未发现静态阻断；候选源码无需修改。没有执行该程序、reference、codec、模型、AST、H 或 ref 操作。

## 固定原件与审阅范围

- 作者 DELIVERY：9f4e6501d8d0918c3a70631665e630ca7e7ea948。
- 完整源码 f8a6c103b14fccac66a15e0a90ca79e642400c46，139 行 / 6,731 B / SHA256 485422716b77c359969aeb810eec8ee4218d3967fe1fdbb954738af58044e060。
- PROCESS 0af4d672960230abf0d116a541732aed37e0c642；CREATE a8d63eecc35976a4e3829c2fd52429fce2a0e35c；合同 3b09109ed1a7c8a8701c2b54162bf2173a6fcea5（全文 13 行）；作者数据核 abc5404afb65578e205697287ef969fe8f10598c。
- 五件全部经正常 Git 取回并独算 bytes/SHA256/Git 相同。CREATE 完整 base64 解回源码并重编码相同；仅四个支持字段，expected_version=absent。
- 独立 39 项文本/JSON/身份核：1d6f4049d1a61613ae6185301adf5cb962987b30。没有把作者六项核当本次执行或原 JSONL 验收。

## 完整性与写入顺序

1. 固定输入是 2,120,332 B / ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225。此针来自 ROOT 已报告完成的 reference 原件；本次没有另读 JSONL 内容、运行它或重验其数学结果。
2. BASE 从根目录逐组件 O_DIRECTORY/O_NOFOLLOW；源/输入/输出每次读取都要求 regular、nlink=1、长度有界、完整读与 before/after/named 七项 stat 相等。源以 SHA 参数自验，输入以 exact size + full SHA 验证。
3. gzip 和 receipt 分别 O_EXCL/O_NOFOLLOW 新建，原输入无写入路径。gzip level=9、mtime=0、嵌入 filename 为空；完成关闭写 trailer 后 flush/fsync，再全读输出并核固定 gzip 头字段。
4. zlib gzip 模式单次反解最多 SIZE+1；必须 EOF、无 unused_data、无 unconsumed_tail、精确 SIZE、逐字等于原文及 full SHA。完整 gzip 的 CRC/ISIZE 因 EOF 校验被纳入；附加成员或尾字节被拒绝。
5. 压缩后再次完整读取输入和源，并要求原 SHA、原 stat 及原字相同；receipt 完整新建后回读。顺序读取只证明这些观测，不构成原子快照或未来不变租约，源码与合同均明确。

## 预算与失败保全

- 正常请求固定 /usr/bin/python3.12 -I -S -B -u，源再要求 CPython 3.12.3；60 秒 / 128 MiB / CPU100 / nice15。
- 仅降低继承 limits：CPU50/51、AS128MiB、FSIZE4MiB−64KiB、CORE0。共享工作检查为 wall/CPU 50 秒，55 秒 alarm 涵盖发布；父 60 秒仍是正常外层门。实际耗时/RSS/压缩率尚未知。
- 两个新数据文件严格合计不超过 4,194,304 B：gzip 4,128,768 B + receipt 65,536 B。源码部署件不冒充这两个生成输出；没有新增网络、子进程、JSONL 解析或科学调用。
- receipt readback 也受 50 秒工作门，故超时或写入失败可能留下 partial gzip，或已落盘含 complete=true 的 receipt 但正常 job 失败。合同第9条已要求 normal terminal success、完整 gzip 收件和独立反解，不能只读 complete 字段认定完成。
- 失败不删除原件、不重试、不换 key；原 unknown/fenced 与独立 v2 reference 历史不被改写。资源字段是发布前观测，不称最终全部费用。

本 peer 仅静态源码/请求/字节身份核验；是否实际输入仍匹配、工具环境符合、压缩成功及完整收件，由 ROOT 后续正常执行原件决定。
