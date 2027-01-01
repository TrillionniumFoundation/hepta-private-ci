# ThreadStore 元数据合同与同 owner 更新竞态

固定 snapshot `85f378d4738b655294ff3b31647a2817ba87232c` 新增全文接受 8 件，覆盖由 1747/3898 到 1755/3898，余 2143；连续四批总新增 19 件。全部 19 源在研究提交 5305c92 的完整字节均与审阅原件相等。未把移动 main 或 support 局部读取纳入本分母。

`take_pending_update` 实际克隆 pending，generation 防止旧确认清除新 patch，这一路无需凭名字修复。另一个真实问题在 LocalThreadStore 的无 staged-entry 路径：同 owner 两次 literal patch 可读取相同旧整行，再分别 upsert 整行，丢失另一个 patch 的 model/token 元数据。完整 SQL 接合与范围在 NOTES_ZH.md。

最小修复正在独立源码审查，尚不由此审计包宣称通过。预期修复范围是同一 store 及其 clones 的 literal metadata patch；不同 store、直接 StateRuntime 和其它整行写入须分别判断。
