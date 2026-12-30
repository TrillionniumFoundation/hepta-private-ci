# R349 全 E0 角点：正常 Colab 运行绑定

Root 已全文审阅 9 件新运行源、固定 8 件父源身份，以及共同矩凸包、四角点、共享 leaf 和严格正概率延拓证明。完整源包为 fb7a8bd5b5f2bcf6209800c15afe50a0043e0ee9。此提交时尚未执行新的 88 个 NDU 备份。

正常私有 CPU600 profile 启动的 Python 并不自带 -I/-B。本适配器明确创建一个真正以 -I -B 启动的科学子进程，原 17 件科学源、CONFIG、冻结表与六个输入逐字不变；没有伪造解释器 flags。

科学子进程不再创建子进程。它仍受原科学 90 秒、收口 110 秒、alarm 118 秒和外部 wait 120 秒约束；CPU 110/115 秒、AS 1 GiB、2M Work 和 P160 均不变。适配器仅部署、启动一次和只读收集，另有 160 秒总寿命、CPU 140/145 秒、每进程 AS 1 GiB。最多两个并发进程；不能把这个外层模型说成整个作业聚合 AS 仅 1 GiB。正常路由 profile 的 600 秒上限不增加任何科学预算。

输入胶囊含精确 25 件，521878 字节；完整 SHA256 为 4a0c109ab2debdb4da80e4213c965bd372886d60f43154b90327ff3688a3dbc5。stage_payload.json 可逐字恢复胶囊、公开 launcher 和私有输入 manifest。胶囊不嵌入公开 launcher；数据按私有输入合同传输。

科学菜单固定为 24 个 terminal 备份及 64 个 root 端点备份，共 88 次 exact_backup / inverse / point_root、4928 次原 point_root 更新和 352 行审计轨迹。没有新采样、模型训练或旧科学重放。全部 65 个科学文件按预先列明名称收集；失败保留已有文件、原 stdout/stderr 和首错，绝不自动重跑。

R349_CORNERS_EVIDENCE.tar.gz 包含原胶囊、科学原件、子进程原日志和适配器回执。源码和保存结果的静态检查不代表科学运行成功；结果须以后续真实 normal execute / collect 和完整归档判定。
