# Desktop helper 取消的控制器审计补充
## 已确认的事实
原 helper `1a2a0e659a6-d253-edbe` 仍为实际 `cancelled / -15`、非 timeout、0 tests started。原完整双流、前后 10673 源码检查与 journal 见此前已发布的 [desktop 验证结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a3ba46639c22280ab4304424c0c0e3bf00c0621b/research/ndu_completion_20261219/invocation_freshness_desktop_validation_20261222)。
本次在实际配置指向的 controller audit 中，定点取到了该 job 的 `process_cancel_intent` 和 `process_cancel` 两条事件。后者记录 `outcome_unknown=false`。公开 JSON 保存这两条原行的完整 hex、SHA 和解析值，不包含其它作业记录或私有启动绑定。
正规取消请求路径已经有直接事件证据；调用者身份和取消理由仍然未知。现有事件 schema 没有 caller 或请求主体身份字段；不能从同一 operator 凭据、时间接近或 SIGTERM 推定是用户、某个 agent、服务退出、自动清理或 OOM。
## 取证边界
依据固定官方部署记录找到安装入口，再通过正常 H 文件接口只读取 runtime-config 和 state_dir 两项路径。对精确 audit 文件的普通搜索因 5 MB 搜索上限拒绝，未发生权限拒绝；随后用正常 H 管理的只读 Python 作业，在 12 秒内部界内读取最多末 32 MiB，并复读同一固定区间确认相等。只返回本 job 的记录，未复制整个 audit 文件，未读取 token、环境值或其他账户配置。
只读观察作业 `1a2a1066f65-d253-f2e2` 实际退出 0；stdout 8013 B、stderr 0 B，双 EOF，完整、持久且终态确认。未更改服务、认证、取消实现或原编译 target。
两条 controller 时间戳属于 controller 时钟；先前 cancel-request 和 worker terminal 属于 desktop 时钟。未校准两机时钟，不能根据它们相差的毫秒数断言跨主机先后。
## 源码关系与未闭合项
固定官方参考源码的 `cancel_job` 在远端操作前保存 intent；取消实现验证原 job/监督器身份，写 cancel-request 后向原监督器发送 SIGTERM；runner 再处理它拥有的 child。源码解释与本次事件/原 marker 一致，但本补审没有把当前 controller 二进制证明为该参考提交。
native request_history 首个可用页面晚于取消时间，无法补齐调用者；request_archive 一次调用返回 INVALID_ARGUMENT，未继续重放。即使共享凭据的 dispatch 元数据可得，也不等于 ChatGPT 用户身份隔离。
本结果没有新的 Rust 测试通过声明，也没有将取消归类为编译失败。后继续验使用独立身份并保留这些原始失败；其结果另行记录。
