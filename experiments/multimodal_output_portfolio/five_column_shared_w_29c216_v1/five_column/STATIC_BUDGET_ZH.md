# 静态调用与体积上界（没有运行测量）

1. 三次成功hull分别枚举31支持，共≤93；一次Farkas有四个法向量，≤15支持；四次J-priority使用旧四约束QP，≤4×16=64活动面；两次margin使用旧五约束QP，≤2×32=64。合计≤236。六拒绝均在面枚举前，既不扩矩阵也不计成功。
2. 一次hull最多request/domain/31face/return=34记录，三次102；J-priority包装+旧完整求解最多21/次，共84；margin最多38/次，共76；Farkas18；Gramerror2；两landing4；六拒绝各request/failure=12。核内≤298。资格外层19request+13return+6exception=38，八组input/return=16，20check和1complete_return，总≤373。512是实际硬门，不是要求制造512条。
3. 最大Gauss–Jordan系统为6×6。按源码完整每行循环，上界(2n−1)n(n+3)/2，n=6时297个Work计数操作。hull每面最多297+80=377；旧五约束QP最多180+106=286；统一每面400足够。因此236面×400加上domain/返回/拒绝验证的保守5600以内，固定矩阵Work计数操作总<120000。旧每对象300000门仍原字保留，不能把这个静态上界当CPU实测。
4. 固定测试的5个2维Gram构造共25×2×2×5=500次有理加乘；其余固定mean/词示例/断言是预写的小有理表达式。它们不冒充Work的精确运行计数，不读取随W维度扩张的数据。
5. journal512×16KiB=8MiB。raw cap10MiB、最多16成员，ZIP_STORED cap12MiB，晚到receipt≤512KiB；无压缩假设。正常工作原件+ZIP+receipt≤22.5MiB，源cap4MiB，声明32MiB工作配额有确定余量；现场64MiB空闲门额外核当前文件系统。
6. 每返回fsync最多373次，源/控制/目录/归档同步另列。这里不估算一次fsync延迟、不把wall减CPU归因到某一I/O原因，也不保证共享host在90/20秒完成。超时按原前缀保全失败处理；禁止调大时间或减少保全后重跑同key。
