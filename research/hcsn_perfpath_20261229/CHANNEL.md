# 两种诊断通道

此处没有主机地址、登录材料或自动任务。仅能在获准的临时环境、程序包与测试二进制通过独立核验之后启动。所有输出固定标注 qualification=false。原 REG130 的正式对照必须另行核验原计划、源树修订、身份、限制组、独立性和时钟。不要将这里的诊断与原批次拼接。

## 同机双服务

主控进入独立的本地诊断目录，运行端与评价端各自创建一个独立 systemd 用户服务。两端均固定 CPU 1，每个限制组使用 25000/100000 的 CPU 配额、2 GiB、零交换与 256 任务。原程序、签收、独立恢复、两端日志、开始后不重试和原计时都保留。两端共享同一物理主机，这项诊断不测试原跨机传输。只读工具脚本放在 protocol 目录外。NEW 为已恢复、构建并执行 seal.py 的独立根。PIN 取封存结果。J 是未创建的新日记目录。

~~~bash
python3 -BS "$T/diagnostic.py" local "$NEW" "$J" "$PIN" 0
~~~

每个命令只运行一个位置。位置 0、1 为两路 R 和 T，2 至 9 为十六路 RT、TR、TR、RT。每次运行都保留 intent 和 relay。协议、阶段、资源、冷读及变更拒绝核验完成后才写 checked，后一个位置要求前项完整且同一程序清单和同一驱动。失败时不覆盖诊断材料。

## 受控三机逐帧中转

仅当已有获准的环境间文件交付渠道时可用。程序本身只读写本地文件和子进程管道。没有 SSH 操作或网络监听。评价机和主控机只需封存的 protocol-only.zip 解到各自的新临时根，禁止加入任何 CLI、模板、私密配置或用户资料。运行端沿用已核验的 NEW。三机各自使用同一份 diagnostic.py。服务工作目录 A 和 S 独立且预先创建，主控工作目录 C 在第一批前必须不存在。以下三条分别在运行、评价、控制环境执行，后续每次只替换同一位置编号 N。

~~~bash
python3 -BS "$T/diagnostic.py" service "$NEW" "$A" "$PIN" "$N" actor
python3 -BS "$T/diagnostic.py" service "$EVAL" "$S" "$PIN" "$N" scorer
python3 -BS "$T/diagnostic.py" link "$CTRL" "$C" "$PIN" "$N"
~~~

两个 service 命令先等待本地 open 包。主控在总时钟开始后才写出两个 open，随后两端创建受限服务。按表通过已授权的传输端逐字节转移单次协议文件，不解析或改写其值。仅传名字严格符合 actorNN_II.frame 或 scorerNN_II.frame 的文件，NN 为两位位置，II 是两位序号。每个包最多 65,536 字节，写入目标须原子且不得覆盖。只传本批明确列出的包。任何模板和后续评价标签都不单独转发。

|序号|交付方向|文件及内容|
|---|---|---|
|1|主控到双端|actorNN_00 和 scorerNN_00，各自 open|
|2|双端到主控|actorNN_01 和 scorerNN_01，各自 ready|
|3|主控到评价|scorerNN_02，start|
|4|评价到主控到运行|scorerNN_03，再 actorNN_02，batch|
|5|运行到主控到评价|actorNN_03，再 scorerNN_04，B1 请求|
|6|评价到主控到运行|scorerNN_05，再 actorNN_04，B1 回复|
|7|运行到主控到评价|actorNN_05，再 scorerNN_06，B2 请求|
|8|评价到主控到运行|scorerNN_07，再 actorNN_06，B2 回复|
|9|运行到主控到评价|actorNN_07，再 scorerNN_08，C 请求|
|10|评价到主控到运行|scorerNN_09，再 actorNN_08，C 回复|
|11|运行到主控到评价|actorNN_09，再 scorerNN_10，done|
|12|双端到主控|actorNN_10 和 scorerNN_11，各自 end|
|13|双端到主控|actorNN_11 和 scorerNN_12，各自 closed，立即转交退出状态|

表中省略统一的 .frame 后缀。相邻两段转发由主控按原正反方向分开写出，禁止从服务侧直接给另一侧。主控从双 ready 后开始计时，至双方 end 齐全才停止，另记带启动和退出的全程。所有受控中转延迟进入计时，包括由人工或工具引入的等待。不能扣减等待或拼接异地时钟。运行中超时原样保留。结束状态也须在主控等待退出的窗口内交齐。

待本轮各进程结束后，将双方该位置的原始记录汇入同一批准环境，保留各自目录。可只把主控的本位置 relay 和评价端本位置的 rows.jsonl、charge.json 合并至运行端的独立目录，不必外送数据库。用下面的命令调用原协议回放和新计量检查。这里 C、A、S 均指本地已收齐的目录，ROOT 含同一份已核对的 protocol。将新生成的 checked 原样交回主控 C，保留同名唯一记录。下一位置需要前一次 checked。

~~~bash
python3 -BS "$T/diagnostic.py" review-link "$ROOT" "$C" "$PIN" "$N" "$A" "$S"
~~~

当前 [channel.json](channel.json) 仅验证了本地模拟消息在独立进程和隔离目录中经 12 加 13 个帧往返的顺序、语义标签、摘要和退出码，7 个负例全部拒绝。测试不产生任何 Agentd 或时限通过结论。
