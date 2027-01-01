# v1 唯一执行结果：载入接口失败，尚无 SMT 证明

原协议 `3a2eb5533c10c5dd716cbe5a829e25a725e109fa0d6935e02e10635cd6351faa` 获 root 源码审查后执行一次。实际本地工具会话为 `89003`，终态 exit 1；初始和终态原工具返回分别保存在 EXECUTION_INITIAL.json 与 EXECUTION_TERMINAL.json。没有重试。

原 qualification/RESULT.json 为 15,280 字节，SHA-256 `41fd96190f1b39be0cd651d6751748dc04e5dbfc8764306e4bd4fa835dde8da8`，实际 status 为 `FAILED_OR_INTERRUPTED`，异常类型 `FileNotFoundError`，消息 `Can't open orphan path`。全部 82 项声明身份在导入前已通过。新 loader 已读取并编译 z3、z3.z3、z3.z3core、z3.z3types、z3.z3consts 五份固定源码；solver 库打开数为 0，SMT query 数为 0，被审 HIA ABI 调用数为 0，模型/训练为 0。

实际主进程 wall 0.8312764200018137 秒、CPU 0.7221695429999999 秒、最大 RSS 43,256 KiB；地址空间 hard/soft 均为 536,870,912 字节，CPU affinity 为一个 CPU，nice 为 10。未读取 cgroup OOM 计数，不把 RSS 或 exit 1 解释成 OOM。

只读源定位表明，固定 z3core.py 在 CDLL 前通过 `importlib.resources.files('z3').joinpath('lib')` 与 `as_file` 寻找包内共享库。新 PinnedLoader 缺少 `get_resource_reader`，标准库因此产生 orphan path。固定 Python 的 FileReader 使用 loader.path 的父目录作为资源目录；这明确指出了一个包载入接口缺口，而不是 NDU 反例、UNSAT 失败或 solver timeout。

执行后新增独立只读 POST_FAILURE_INPUT_READBACK.json，14,635 字节，SHA-256 `457b529e62dc56a0beb742bf3e548fad88eae9cf2a6e1929ebfc8293d7849026`，逐件重新校验 82 项原输入，全部仍与冻结声明相符。没有重新导入 checker 或 solver，没有读取任何私有模型、执行新查询或重跑原 corpus。

原五源码、协议、设计、source manifest、原实际结果和旧 9,380 次 NDU 资格均保留原字节。补包资源接口只能作为另行审查的新版本，不能覆盖本次失败或自动重放原命令。直到新的实际证明完成前，最终 ELF 全输入精化仍未建立。
