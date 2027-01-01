# 旧 PRED 保存终端的条件风险消费者

**当前只有已写源码与数学推导，没有消费者数据执行。** 原 R1 唯一调用的临时输出在执行器恢复后不可取得，真实退出码和科学调用数未知；本工具不重放该调用。它要求真实成功外层回执、原 stdout/stderr、完整 512 条记录和原 ZIP 全部字节一致，缺任何一项就拒绝。

## 文件与身份

- [THEORY_ZH.md](THEORY_ZH.md)：三个条件风险恒等式、模型假设、数值与证据边界。
- [PROTOCOL.json](PROTOCOL.json)：独立预冻结消费合同。
- [INPUT_PINS_TEMPLATE.json](INPUT_PINS_TEMPLATE.json)：未解决的原件哈希全部为 null，不能直接接受。
- [STATUS.json](STATUS.json)：消费者执行 0；原调用终态未知。
- [SOURCE_ONLY_CHECK.json](SOURCE_ONLY_CHECK.json)：只记录实际标准库 AST 语法与源码身份检查，不是运行资格。
- [consume.py](../../../tools/hcsn/pred_terminal_conditional_risk_20261231/consume.py)：只用标准库读保存字节，不导入候选模型、原过滤器或生成器。

源 SHA256：566d2016a7d2212a46bb0024138b307c892add7ab287ca93ac688587d2927856。

协议 SHA256：2b54249d0f2b24bbc72613000a17e85ef82a270600fa6b04003a6a77c78f022d。

原 R1 协议继续固定为 119ec91fd7e8a3a50dc43cece1c38540b344933fc785f61ef9ca04eb5d7ffad5；本切片不修改它。

## 读取与算术范围

程序只读取两个旧失败族各 128 个完整镜像对，共 512 条终端记录，核七个数组的完整身份、形状和有限性。实际动作采用原 plus - minus > 0，不会因浮点规范化差异换成另一规则。

逐行及逐镜像对精确保存 0–1 超额风险和单坐标 Brier 超额风险。KL 使用 400/440 位 Decimal 的两种等价表达式核对；无限值显式保留。所有风险都是原冻结名义参考律下的**条件期望**，不是新增隐态真值、总体统计结论或因果归因。

进程 CPU 上限 60 秒，main 墙钟上限 90 秒，输出上限 4 MiB。最多消费 512 个终端、256 对、6144 次 Decimal 对数；模型导入、过滤器更新、生成样本与 provider 调用均为 0。当前没有启动此程序，因此这些是将来的明确上限，不能冒充实际成本记录。

## 恢复后唯一可接受的调用方式

只有在原调用的真实成功字节重新取得、由独立审查确认来源，且本消费者已审阅后，才可用真实哈希填写模板。必须保留原外层退出记录；不能通过另一次重放重建所缺文件，不能用 accepted=true 的内层 JSON 代替外层终态。当前条件不成立，以下只是接口说明：

~~~bash
python -B tools/hcsn/pred_terminal_conditional_risk_20261231/consume.py \
  --protocol research/cell_system_review_20261231/pred_terminal_conditional_risk/PROTOCOL.json \
  --protocol-sha256 2b54249d0f2b24bbc72613000a17e85ef82a270600fa6b04003a6a77c78f022d \
  --input-pins VERIFIED_ORIGINAL_INPUT_PINS.json \
  --outer ORIGINAL_OUTER_TERMINAL.json \
  --stdout ORIGINAL_STDOUT.log \
  --stderr ORIGINAL_STDERR.log \
  --archive ORIGINAL_RAW_DIAGNOSTIC.zip \
  --panel HCSN_Regime_Panel_Completed_20261231.zip \
  --output /tmp/hepta_pred_terminal_risk_attempt1
~~~

文件名中的 ORIGINAL 和 VERIFIED 表示必须提供的实际原件，不是可以自行生成的资格。输出目录必须新建，且位于原产物、原日志目录之外。成功消费时输出逐行 ROWS.jsonl 与完整逐对 RESULT.json；如果未来的消费失败，保留其失败记录和部分分析文件，不重写原件、不调门或自动补跑。

输入 pin 仅提供字节保管和相等关系；它们不是签名、执行主机证明或 Hepta owner 权限。本工具不授予 adoption，不改变原十族门，不从旧 base/HCSN 分数构造概率。
