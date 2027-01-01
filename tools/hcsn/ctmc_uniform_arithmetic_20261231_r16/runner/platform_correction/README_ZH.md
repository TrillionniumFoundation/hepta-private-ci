# 单进程元数据最小修正

根审在 da494d142a3981dd318adad55894b3bb6bc44374 的 wrapper 中发现 platform.platform() 可经 CPython platform 的 processor 查询启动辅助 uname 进程，因此旧源码尚不能支持声明的零子进程合同。R16 尚未执行数值资格。

本修订仅移除 platform 导入，并把一个运行元数据字段改为 sys.platform 及 os.uname() 五字段；没有调用 platform.uname()/processor，没有增加子进程。SOURCE_REVISION.diff 保存两处精确修改。数学七源、资源门、输入、request、归档与失败逻辑均未改。

变化后的 wrapper 独立做一次 AST/hash，实际 H job 为 1a2cdd5d17d-13a23-5a55；原 da494d 静态准备仍保留，不能把旧 AST 记录当作新字节审阅。新准备只解析 wrapper，零导入该源、零 wrapper 运行、零数值求值。新 wrapper 33818 B / SHA256 c8a5da6adeac30d0a3e0b86ffd5f78c76ca0172d79ebaf01a63db01ebd532809；RUNNER_MANIFEST 1026 B / SHA256 3f45f2f5bddce1cc98a35bd089cee2063849b97313ee0d68dee445b183a1f1d6。

旧 R10 也调用 platform.platform()。其科学原件、实际门和历史成本均保留；另在 R10 根目录记载辅助进程未独立核计的范围修正，不追溯伪造完整进程观测。
