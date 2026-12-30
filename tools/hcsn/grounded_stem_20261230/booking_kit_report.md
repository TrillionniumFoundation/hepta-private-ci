# 使用 LibreOfficeKit 复现本地预订草稿

**两组结果均与已封存的命令行 Calc 基线逐字节一致。** 28 项自制对照写入 4 行。144 项独立对照写入 10 行。两组分别比较主转录和独立复核结果，共四份文件。只改变电子表格的保存和重新读取方式。没有重新生成模型预测，也没有更改授权门槛。

## 实测

| 测试组 | 提案 | 票据 | 实际写入和撤回 | 首次保存峰值 KiB | 重开峰值 KiB | 重建会话后重开峰值 KiB | 控制器峰值 KiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| 自制对照 | 28 | 26 | 4 | 144464 | 148612 | 148756 | 14976 |
| 独立对照 | 144 | 64 | 10 | 144344 | 148440 | 148592 | 15104 |

单个办公进程的最大峰值在这两次运行中分别为 145.27 MiB 和 145.11 MiB。每组串行启动三个真实 Calc 子进程。每个子进程通过 Linux `getrusage(RUSAGE_SELF)` 在原生对象关闭后记录驻留集峰值。控制器另查 `RUSAGE_CHILDREN` 的最大单子进程峰值。它们是单进程统计，不能相加作为同一时刻整机物理用量。对每个原生子进程施加 1536 MiB 虚拟地址空间上限。不同机器和批次的峰值可能变化。

独立组有 64 份许可，其中 10 项写入，54 项未写入。全量首投中 39 项否决或修订，8 项参数不一致，87 项未请求提交。初始写入后重复投递没有重复写入。10 行在冷重开后逐项核验，再一次性撤回。输出保持原组的未完成项，不能把真实桌面程序的成功重放解释成 64 个任务都完成。

| 组别 | 主转录 SHA-256 | 复核结果 SHA-256 |
|---|---|---|
| [自制](booking_kit_synthetic.json) | `d17d2286c7da941ae96644eb7c4c309b87413eef5b941d115a90f664079b10b2` | `a375fd4850bf9e3eefd80153f9feb77f15581e8dec532d70d89d7b9756b46818` |
| [独立](booking_kit_next.json) | `46365419102bd36ef133bde052fb6070f2033f64e6b11e954800adb909d62119` | `b90d957320ba784f5b46bbf6b4121090d22659b08d8d334ecc4e0c36e2a8764b` |

独立组的有序可见单元格摘要为 `fb7e830dbd4341f3bebb3bfe78852ad4e5ebe35318e20496453fc17bef022057`。比较的是整份流程 JSON、复核 JSON 以及单元格，不主张两个 ODS 容器的时间戳、ZIP 元数据或显示像素逐字节相同。首次两组的内存原始数据见[自制组](booking_kit_synthetic.memory.json)和[独立组](booking_kit_next.memory.json)，另有[独立复跑记录](booking_kit_repeat.json)。

## 适配方式

[启动器](booking_kit.py)核对 `booking_desk.sha256` 的原摘要和各文件摘要，然后仅在自己的进程中替换原来的 Calc 读写类。授权来源、字段验证、每次决策、磁盘回执、撤回和重投等全部沿用原函数。命令行参数和标准输出保持一致，内存记录单独输出到标准错误流。原 `ods:calc8` 阶段名称保留以供识别，实际调用 LibreOfficeKit 的 `saveAs`，目标格式为 `ods`。

[原生子进程](booking_kit_native.py)直接调用系统已安装的 `libsofficeapp.so`。子进程首先检查受控路径、构建号和使用的函数表长度。首次从脚本生成的纯文本 FODS 保存到 ODS。重开时另起进程加载原 ODS，再另存临时 ODS。Python 的独立 ZIP/XML 读者分别检查原件和重开导出的副本，按整表比对，每次加载后还核对输入文件没有变化。每一进程的 `HOME`、`TMPDIR` 和用户配置目录互相独立。进程继承原回放器的本地套接字限制。不连接外部服务，不真正下单或访问用户应用。

仅针对 Linux 内置的 LibreOffice 构建 `2c87e51eeaa2b413ff4ae097b2705eea1995d8e5` 验证。使用[公开接口布局](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/include/LibreOfficeKit/LibreOfficeKit.h)和[初始化声明](https://github.com/LibreOffice/core/blob/2c87e51eeaa2b413ff4ae097b2705eea1995d8e5/include/LibreOfficeKit/LibreOfficeKitInit.h)中的最小函数集合。其他安装位置需适配 `PROGRAM`，其他 ABI 和版本未经验证。

命令行后端在另一次合成压力环境下曾返回 137，未产生目标文档，子进程峰值达 3,189,796 KiB。因未在相同负载和相同控制条件下对两条路径进行配对测量，不用那次退出值推断加速倍数、内存节约比例或终止原因。

## 复现

本组与原 `booking_desk` 文件可放在同一目录，也可保留同级的 `booking_kit_lab/` 和 `booking_desk_lab/`。以下命令在本组目录运行。第二个命令仅测试自制组。第三个命令同时测试两组，`SECOND` 表示已公开 144 项实验的目录，要求存在 `booking_next_tickets.jsonl`、`booking_next_memory.jsonl`、`booking_next_desk.json` 和 `booking_next_desk_check.json` 这四份原始文件。比较程序会核对四份原始摘要。

~~~sh
sha256sum -c booking_kit.sha256
python3 -B booking_kit_compare.py
python3 -B booking_kit_compare.py "$SECOND"
~~~

如要回放新的、已独立封存的本地演示输入，请按原报告的十字段方案提供两个原始 JSONL 文件和各自的 SHA-256，不在接入层改写记录。

~~~sh
python3 -B booking_kit.py "$TICKETS" "$TICKET_SHA" "$PROPOSALS" "$PROPOSAL_SHA" > run.json 2> memory.json
python3 -B "$BASE/booking_desk_verify.py" "$TICKETS" "$PROPOSALS" run.json > checks.json
~~~

`BASE` 指向原回放器及其复核脚本所在目录。没有任何合格行时，沿用原程序不启动办公子进程的行为。检验程序 [booking_kit_compare.py](booking_kit_compare.py) 只针对本次两组固定的非空结果，不能用来替代任意新输入的独立复核。
