# 原始审阅与传输负记录

独立 saved-data reader 仅运行一次：exec chunk ec0d25，exit 0，28,729 项检查通过。没有 reader 数值/字段负核，也没有再次运行科学源。

准备 Git 交付时，首次尝试把五个完整文本放进一个 exec stdout JSON；工具输出在第 524,288 字符处截断，functions JSON.parse 因字符串控制字符报错。这发生于报告装载，尚未调用 Git create，不是科学输出或独立数值审阅失败。随后只按每片 180,000 字符读取，共 19 片，检查每个文件字符长度，拼合完整原字后 Git create 返回本地预计算 SHA，五件均再 fetch 全字相等。

首次批量 Git create 还收到一次 `aborted before dispatch`，因此没有执行该次 create；重送相同请求后全部成功。未覆盖源、报告或检查原件；没有以传输重试补跑 DP/exp/log/model。后续索引与本说明另按完整 Git readback 固定。
