# 原 raw2 源码准备的真实终态

本条只收回原任务，不重新运行：`hcsn-r11-observer-ee6104-raw2-source-prepare-v1`，job `1a2ccb9b369-13a23-4f5c`。相同键恢复返回 `reused=true`、`retried_launch=false`，权威终态为 failed / exit 1，日志完整持久，未触发外层 timeout。此前控制面断连期间的 UNKNOWN 观察保留，不被改写。

## 原始证据

- 源码固定提交：5e3cfd8c35d6286168cd500a25440d4ce62add7b；SHA256 b210a135f182b3c75573bd500499a633b2413faf2ea8bb1cf9e7ce26ba89073d。
- 标准输出 93,753 字节，SHA256 0dc3c3fbb987191f09d0173873f800fbcd9488b264500ad262b1f32e1bb02eaf；6 个无损分页收取。
- 完整准备记录 301,822 字节，SHA256 102962a496147fc709ac631855b5c73ee4487d1bc924402cd2df7d7456feea90；5 个绑定同一文件版本的二进制分页收取。独立本地标准库重新计算两份原件哈希，均匹配。

## 失败及成本

原运行耗时 366.97986080899136 秒。初始 1,266 文件、32,158,897 字节；成功保留 636 文件、16,589,208 字节。其余传输遇到 HTTPS 握手/读取超时，随后固定 360 秒准备期限拒绝后续下载；完整记录保留 630 个逐文件失败和 1 个最终准备失败。两个 Git 元数据只读子进程均成功并回收。没有到达 patch、format、compile、test 或部署。

这次失败说明逐文件连接的传输路线在该环境下未于预算内完成，不是补丁编译或测试失败。后续可仅复用经固定 Git blob 验证的缓存并修复传输方式，使用新的源码准备身份；不能把它当作原 HIA 登记的重试。原 HIA source registration 仍为 UNKNOWN，原生数值面板仍未执行。

完整字段与所有逐文件失败均在同目录 SOURCE_RAW2_PREPARATION.json 和 SOURCE_RAW2_STDOUT.jsonl；SOURCE_RAW2_TERMINAL.json 只去除控制器账户及私有路由路径，保留原 job、request digest、状态、计数与哈希。
