# R2完整运输输出上界与正常stdout

范围为当前冻结transport、Linux/CPython标准标量返回合同与固定21源；不是恶意Python对象安全边界。正常OS资源失败仍可能使整个进程未知，需原任务终态。

## 外来值准入

- 五个package metadata先记returned，后要求exact str、ASCII、≤128；违规只保留package/type（ASCII有界表示≤80字符）及Py_ssize_t长度，不声称已全存未准入字符串。
- hostname须ASCII≤253。模型最多4 redirect，只存host、path SHA、status及query_recorded=false；signed query和HTTP原exception正文不进record。
- type/reason_type先转ASCII有界表示、最多80字符，own code<120 ASCII字符并满足有限条件；status仅100…599 exact int，errno仅signed32 exact int。顶层最多3个错误，每项JSON≤2048 B。
- 9个source固定URL均≤512；body相关累计≤文件字节+1，HTTP open≤5；每次非空buffer至少1字节，故partial动作计数也有固定字节上界。正常有限time/resource标量的文本长度有限。
- native原receipt≤65536 B，且encoded(parse(raw))==raw。仅选固定15字段；紧凑投影不会大于canonical原文。下面仍取6倍文本编码余量393216 B。完整原native receipt另入archive。

## 最终512KiB静态分配

|部分|上界B|依据|
|---|---:|---|
|native固定投影|393216|6×65536，宽于canonical实际子树|
|9个asset|73728|每项≤8192，模型4个host已计|
|archive identity roster|8192|最多20项，每项≤256并留结构余量|
|其他顶层/io/metadata/成本|32768|固定字段；5×128版本、短scope、固定SHA/size、有限标量|
|最多3顶层错误|8192|每项≤2048加结构余量|
|合计|516096|小于524288，余8192|

非模型asset无redirect，每项完整/失败≤4096；模型≤8192。PREPARATION在native前写，其8×4096+8192+16384顶层+2048错误=59392 B<65536。执行仍检查真实完整序列化长度；不再拿digest替代完整结果。底层资源故障不等于保证完整输出。

## 日志路径不是artifact容量推断

已完整读部署resource_profiles.py，14926 B/SHA c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa。L17–24显式PUBLIC_ML=(600,32<<20,8<<20)，FIELDS=(max_wall_seconds,max_artifact_bytes,max_output_bytes)。故输出8MiB与artifact32MiB是两个明确合同。

已完整读hepta_compute_base.py，144607 B/SHA63ec061e19a68196d5fa691f6f81b85565a27551aaf1a5bf987bacc4e8da902f。L2261–2290：stdout/stderr分别从offset0以16384B分页，最多1024页；verified、base64 SHA、连续cursor、总长≤collect max_bytes，EOF后atomic_write outputs/logs/<stream>.log并标complete。原source/body和只读观察身份已保留，不需新probe。

原outer64KiB+transport512KiB=589824 B<8MiB。科学child stdout/stderr由原outer转入文件/archive，未重复灌入父stdout；两个父输出均flush。正常provider额外初始化日志归其上限与最终EOF证据管理，不推断为零。静态合同仅表明可收取容量，不能冒充本次已持久化成功。

artifact26MiB+512KiB=27787264 B<33554432；原科学预算/profile不变。来源/打包/准备是同PID重叠成本，不能简单累加；只与原wait4 child分别报告。
