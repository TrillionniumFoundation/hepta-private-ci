# v2 包资源接口修复：独立执行前窄审

## 身份与结论

该修复准确对应 v1 实际发生的导入缺口，未发现需要阻止一次新版本有界资格的源码问题。本文件只给源码与契约意见，没有执行新 loader、导入 Z3、启动查询或调用原 ELF。

新 `PROTOCOL.json` 为 37,822 字节，SHA-256 `54456033b10d6ed56f0767fe736a3b174aa11dd8606fac44912bebb8d63bf723`。`SOURCE_MANIFEST.json` 为 1,817 字节，SHA-256 `b2f473e39f690d845279d6c1533824da1e4c612322696466c9ee26e22ad11539`。唯一改变的执行源 `proof_custody.py` 为 4,555 字节，SHA-256 `1bfd6bdc76d26a3cddf41c33388bcf5583d2e701cd579e3627b88abb22890f5c`；实际源差异为 685 字节的 `RESOURCE_READER_ONLY.diff`，SHA-256 `e73e31a9b29b7d1329d4bb2103aa487e0662e07fbfa93993c9947e7d3ea2ca5a`。

本次逐项只读核对新协议的 **87 项目录输入**，全部大小/SHA 与声明一致。核对时新 qualification 目录不存在。原 Core/object/ELF、solver 及原 checker 身份没有变化。

## 唯一执行源变化

`PinnedLoader.__init__` 保存已声明的 `entry['path']`。新增 `get_resource_reader` 仅为 `__init__.py` 包入口返回标准库 FileReader，普通模块返回 None。已经核验的源码仍由原 `exec_module` 从固定 bytes 编译执行；没有改成普通 sys.path 导入或使用旧 pyc。

我只读实际 Python 3.12 标准库 `importlib/resources/readers.py` 中的 FileReader：其构造取 `pathlib.Path(loader.path).parent`，`files()` 返回这个真实目录，`resource_path()` 返回目录内资源路径。因此新增属性和接口能为固定 Z3 的 `resources.files('z3').joinpath('lib')` 提供所需文件系统资源模型。未更换 Z3、复制库、清除环境选择或扩展 solver 搜索路径；原 ctypes audit 仍只允许固定 libz3.so 的规范路径。

标准库读到的 FileReader 源文件 SHA-256 为 `10884a02b4a97636887fcedc7bae248a4ff42f3e52abb80d613cc0b2190b6ce9`。这是一项静态接口核对，不是声称新路径已成功运行。

## 未改变的证明和资源合同

我逐字比较了两个版本的 `checked_mul_core.py`、`checked_mul_x64.py`、`validate_ndu.py`、`run_proof.py`，四份完全相同。新旧协议的 limits、obligations、input_contract、original_checker_source_identity、original_solver_identity 和 subject_input_keys 也逐项相同。

因此本版继续使用五个完整原始 u64 输入词，只有原 SysV live-stack 假设，未把合法数值域写入前提。五义务、逐项期待值、同一 60 秒 checker 期限、unknown 失败关闭、512 MiB/单 CPU/nice/90–95 秒 CPU/180 秒 wall alarm、文件和输出空间上限均没有扩大。subject 的编译、链接、原生执行以及旧 9,380 次 corpus 重放仍被禁止。

新协议只更换任务目录和该 loader 的源身份，加入修复说明及原失败的身份绑定。v1 原协议 `3a2eb553…51faa`、结果 `41fd9619…de8da8`、exit 1 和 82 项末查仍被保留。`maximum_attempts = 1` 指新版本至多一次，不能抹掉已发生的第一版本失败。

## 仍须由实际运行回答

修复目标是在原错误点提供必需接口；源码审查不保证后续所有 import、模型构建或五个非线性位向量查询会成功。只有后续真实五项满足声明期望、所有身份和期限检查成功且进程正常 exit 0，才可报告这份固定组件的独立模型精化。任何后续异常、反例、timeout 或 unknown 必须按本版本原样保留，不能自动调参重试。

完整硬件 ISA、Python 检查器可靠性、loader/libc 合同、实际模型域和概率来源仍是原范围边界。即使证明成功，也没有新的模型收益、NDU 实际改进或生产采用权限。

本审查新增 solver import/查询、机器执行、HIA ABI、模型调用及修改源文件均为 **0**；只创建本独立审查文件。
