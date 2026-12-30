# 双语提议经隔离窗口写入和撤销

[14 次人工输入](lab.py)共 13 个不同文本，依次经过七路事件核、HIA θ、[时间字段程序](../bilingual_slots/README_ZH.md)及通用标题检查。使用构造的上海时钟。共 40,824 次 HIA 高位调用。11 次产生[草稿](LAB_INPUT.json)。缺时刻、否定、未路由的三次无写入。人工已查验这些例子，非独立自然请求。实际公开请求的表现见[时间语料评测](README_ZH.md)。

在桌面和 Pocket4 的 Linux 系统分别开全新的 Xvfb 显示、Tk 测试应用和临时 SQLite。输入仅含上述人工草稿。xdotool 发送十六进制封装与固定按键。读取目标是自建表单，不是 Android 日历、系统闹钟、用户账户或生产应用。两个宿主各自重复相同的 11 个操作。桌面上的路由结果和手机 Linux 上使用的结果均由同一个 CPU 预先生成，没有在两台设备上重复语言推理。

|观察|每个环境|
|---|---:|
|新增 / 重复冲突 / 查询 / 删除|3 / 1 / 4 / 3|
|输入十六进制字符 / 固定按键|6,887 / 58|
|只读 SQL 状态核验|40|
|截断输入拒绝 / 旧授权重用拒绝|1 / 1|
|刻意丢失回执后先确认、撤销再重试|1|
|末尾撤销 / 最终对象数|6 / 0|

[原始两份返回](LAB_RECEIPTS.json)完全一致，[核对程序](lab_grade.py)逐项检查生成文件、程序摘要、预设结果和可见对象数。[结果](LAB_GRADE.json)只验证这一小批传输和存储。此前故意遗漏的是回执，不是实际写入。程序先通过只读连接确认落盘状态再撤销，不会将失去回执视为失败并直接重做。撤销时也核对每个旧状态。临时目录在退出时释放。

## 复验

在上级研究目录执行。单次实际图形运行要求 Linux 上有 Tk、xvfb-run、Xvfb、xauth、xdotool 和时区数据库。不要将表单移接真实应用。完整 CPU 推理需要上级 HIA 环境。仅运行图形部分时可复制[文件清单](LAB_PINS.json)对应七个输入，保留相对路径。

~~~sh
set -eo pipefail
export OPENBLAS_NUM_THREADS=1
python -B calendar_eval/lab.py input | cmp - calendar_eval/LAB_INPUT.json
python -B calendar_eval/lab.py | cmp - calendar_eval/LAB_TRACE.json
python -B calendar_form/run.py calendar_eval/LAB_INPUT.json
python -B calendar_eval/lab_grade.py | cmp - calendar_eval/LAB_GRADE.json
~~~

第三行生成当次新返回。末行读取仓内两份存档重新验收，不会自动把用户主机上的新返回当作此前两个环境的结果。
