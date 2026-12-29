# deep 185deb 实际失败的完整回读

实际任务 `1a2c2b41b5e-49c7-18265` 保持 failed、exit 1、完整且 durable，非 timeout。stdout 为 2,508 字节、stderr 为 0；程序 elapsed 为 3.802231537993066 秒，closing 为 0.509358852985315 秒。

唯一原异常是 F02 外层 ZIP 路径不存在：

`/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v5/unit_02/forward_once_v1.original.zip`

失败发生在检查 F02 69 个路径名字和 stat namespace 之后、读取外层 ZIP 之前。本次不能声称已读完 F02 的 69 份当前正文、44 帧或 ACK。结果中 F03 与 preparation 子范围实际成功，整体仍失败。

## 已完整保存的实际范围

F03 核过 69 个归档成员、44 frames/44 groups、42 captures、2 events、531 个不可变 records、12 request/return pairs，采用真实优先 GROUP_CLOSE。V5 source `08d556` 与 preparation `026960` 分栏保留。preparation 核过原 299 字节 binding、同次运行 normal、30 成员归档及历史库存来源。这不是当前环境的新观测。

归档 `files/ORIGINALS.zip` 完整 2,252,694 字节 / SHA256 `6a46e079b35ea9bc4fc4790d02b4c132e83afc08fd2e43acfb59ce50ebfe41c8`。固定 version 连续 35 片，最后一片 24,470 字节。全 143 成员、9,603,090 展开字节、142 FILE_INDEX 行均逐字 SHA/CRC/EOF 核对；嵌入 30 成员源包同冻结 185deb。RESULT、receipt、SOURCE before/after、21 输入原件以及已完成子范围的 248 个最终 token 均已关联。

`WHOLE_READBACK.json` 为 56,978 字节 / SHA256 `a47cb574a1fa79a0ae14100d4f6c502ed406c8c7eeb25e21671bf7ea9e80b9df`。原 RESULT 为 6,012 字节 / `087c19da64f0094cdbf781a630af87043357496a1f1838e223a3582cd167dc9d`；独立 receipt 为 2,508 字节 / `67a0d20b0073f5b6076929f369b152f1ade0fba78bad60eee4bff864c705ccef`。

H 只读实际调用共 42 次：1 status、1 logs、3 file_info、37 binary_read。没有重启 reader、没有恢复或新科学。所有原工具封套和 content text 在 `tool_originals/`，全部展开原件在 `whole_originals/`。

后续 88907 确定性恢复是新的独立 actual，不会改变这里的失败结论。新 deep 必须使用独立 namespace 重新完成相同谓词；本档不能当作两 F 全部已准入。
