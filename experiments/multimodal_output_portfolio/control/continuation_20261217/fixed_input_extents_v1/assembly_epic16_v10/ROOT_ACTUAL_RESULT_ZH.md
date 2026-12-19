# EPIC16 V10：实际组装与完整原件接收

正常 HeptaRuntime 作业 `1a28c5f11e5-774e-72da` 使用冻结 graph `b52f6bf`、driver `2768978`、binding `7441ec2`，返回 success / exit 0，非超时。正常终态确认 115,200 B stdout 与 0 B stderr 完整耐久。ROOT按原offset补齐8页stdout，text与hex逐页对应，拼接后与磁盘receipt原字完全相同。原请求 SHA256 为 `60e85cadbf71a495525e98a836b6dc7bfe973d52c71dd39b797ef598a87e2a71`。

## 实际结果

- 16 个完整视频共 1,956,384,776 B；每件 worker 全文拼接/读回后的 MD5 与固定 publisher MD5 相同，保留每件 SHA256、Git blob及原 stat。
- 已使用 708 个固定选中分片；源图实际读取 1,271 个唯一元数据路径、12,586,717 B。没有新网络请求、模型加载或科学训练。
- worker 自身 CPU48.439831秒、elapsed55.80541832186282秒、RSS39,444,480 B；这些是在最终receipt出版之前的采样，正常外层成本另由H原件界定。
- 68份完整证据共857,735 B，加receipt115,200 B合69件972,935 B；低于原1 MiB元数据门。16个大媒体文件另按固定输入大小核验，不包含在元数据门中。
- 运行前后记录的cgroup MemoryMax均为1,073,741,824 B，cpu.max均为100000/100000；源码metadata后验未变。磁盘空闲值只是观察。

## 完整收件

ROOT通过6次正常read_multiple_files收66件小文件，另对两件大object记录及receipt使用正常file_info和固定version的binary_read。全部业务原件独立核bytes/SHA256，再create_blob取得与声明相同的Git身份。完整stdout亦已正常接收，绝未重新运行组装以补日志。

COMPLETE_RECEPTION.json列出全部69业务原件、各次正常版本、27份正常读取原文与失败历史。raw JSON中的纳秒和宽整数始终按原字保全；索引只是另行生成的数据映射。接收者没有再次读取1.95GB大媒体，媒体内容检查来自上述固定worker的真实运行。

V9的exit1/零对象失败与旧静审原样保留；V10只对三个固定历史prefix的stat7身份作局部投影，未扩大通用身份门或提高预算。旧failed/unknown传输、未来fence和未知费用也仍各自保留，不能从新组装成功推断旧未知成本为零。

## 后续准入

完整输出数据已收到；独立交叉审阅另行记录。P的唯一元数据输入仍受8 MiB实际门约束，不能用ASM的12.58MB读量代替P实际读量；P输出4 MiB/152件，E输出8 MiB/295件。当前这次组装不证明科学环境恢复、P/E、64次encoder前向、训练或NDU收益。
