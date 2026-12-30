# 新题独立票据与原生表格回放

**144 次模型输出中只有 10 条写入临时工作簿。** [已封存的提案](booking_next_seal.json) 只有 18 条请求写入。其中 8 条与独立参考的七字段不一致，全部拒绝。其余 126 条未提出调用，其中 39 条含拒绝或修订信号，87 条没有请求。64 个允许项中有 54 个没有成功写入。不能用过滤后的 10/10 取代原始的 10/64。

评分完成后，单独执行 booking_next_tickets.py，从独立参考的 64 个明确允许项生成离线草稿票据，和模型输出逐行核对。参考票据限定相应行、全部七个字段与时钟窗口。所有写入字段取自模型输出。仅保存本地模拟草稿，未发送商业预订或访问真实用户服务。

- 未授权和过期两组都没有调用办公程序。正常条件下，三个新配置的 Calc 子进程分别完成建表与两次冷重开。表格包含一行表头和十行草稿，通过压缩包内逐格校验和冷重开校验。三个进程均返回成功，目标文件存在。
- 重复请求未产生额外写入。重建会话后读回一致，第一次撤销移除全部十项，第二次无变化。撤销后重建会话再次请求仍未复活。13 个转录篡改对照均被独立核验器发现。
- 这里没有用真实用户授权做测试，临时草稿仅为七字段投影，执行依赖完整的离线参考。未经核实的新对象不能据此自动授权。

[原始提案表现](BOOKING_NEXT_RESULTS_ZH.md) · [回放转录](booking_next_desk.json) · [独立核验](booking_next_desk_check.json)。使用与 [原生回放器](booking_desk_report.md) 相同的离线环境即可重放。

```sh
python3 -BS booking_next_tickets.py booking_next_reference.jsonl | cmp - booking_next_tickets.jsonl
python3 -B booking_desk.py booking_next_tickets.jsonl cecfcd8ecac91fc78462361f7433a55e61cb24ab8ce1daba13862e9357c5222a booking_next_memory.jsonl 2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996 > "$OUT"
python3 -B booking_desk_verify.py booking_next_tickets.jsonl booking_next_memory.jsonl "$OUT" | cmp - booking_next_desk_check.json
```
