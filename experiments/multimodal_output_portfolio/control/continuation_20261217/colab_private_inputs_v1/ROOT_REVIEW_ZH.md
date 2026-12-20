# Colab私有输入：冻结代码及本地功能验证

冻结package 74a4871feadf3584ee14bcf3b920feefa710d03b的23件payload共460,876 B。ROOT读取helper/runner全文、七源码46处原字替换、实际provider上传、base plan/execute、engine、账户入口相关完整段和合同。原64 KiB控制写入保持，新增明确opt-in的完整私有输入协议，采用正常已认证Contents上传、同kernel前后回读。

入口必须显式--colab-private-inputs-v1、Colab CPU、60秒profile。每项≤4 MiB、总≤8 MiB、≤16文件；完整manifest/source/archive/account/task/intent与durable claim绑定。child前后核输入全字节；重复key复用原job，未知结果不能自动换账号或新发任务。

子进程AS/CPU/file/no-file/affinity/nice不等于聚合cgroup或同UID不可变挂载。父kernel、SDK上传、解包和收集不在child AS内。原任务所有权、授权、busy/session/idempotency不放宽。

本地功能DELIVERY 0ddad410706096b612eda72cdf47f6e62e1f76b8已完成：8个不同Python后像解析；1,856 B声明输入形成2,483 B档案；真实helper/base router/adapter/runner在模拟外部传输下完成一次private child、前后核验和collect。原/新普通路径各成功一次，intent/digest/output相同，重复调用单次派发。三次工程执行合计14.140948086秒，138原件完整归档，23冻结payload未改。

保留两次夹具错误：隔离adoption plan命名空间缺os；旧ordinary的32 MiB FSIZE高于已继承4 MiB硬限。最后只补尚未完成的普通路径，未重复成功private路径。155条记录中154正、1保留失败，不称154项互不重复测试。

这是实际本地child与模拟传输，不是Colab实验。四个生产adoption依赖源码本地缺失，只执行精确plan方法AST；未导入完整adoption模块。安装SDK的ContentsClient.upload本体未读到；原/新实际调用形状相同不能代替真实上传。

后继create-only安装准备将46个新release文件与三处live entry/map切换分开。切换只能在新正常file_info/fullSHA与expected_version相符后逐项binary_write；源漂移即停。真实小private stdlib探针、同kernel前后输入/资源回执与collect待执行。旧v13私有输入拒绝和先前Colab解析LP成功分别保留。
