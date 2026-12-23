# qiqian Google namespace 首错与单文件来源修复（SOURCE ONLY）

## 原始证据

父 publication：3411366bf55db53ee5e4e7bcaff05eec9a18be63；freeze：7bb27eb2030950ae3135bc8bf91f9e78bc7b8f34c499d372df0e4bc74baab7a8。
232 个普通原件的 archive 为 3,468,988 B / 8b33e59eb115d8496287ca9c666f3796f7620641f3a6cd7fb383c141d791368a；首末字节不变。
只读核验 H1a2a3ebd015-d253-14877 与定向补读 H1a2a3f22e09-d253-14916 均真实退出 0、完整双流与 EOF；没有重试科学任务。
首错链：worker.py:268 → closure.observe("imports") → _loaded → distribution → OfficialWheels.select。
被拒绝 module google，文件 /usr/local/lib/python3.13/dist-packages/google/__init__.py，唯一 owner google-colab 1.0.0。
实际 https://pypi.org/pypi/google-colab/1.0.0/json 返回 HTTP 404；stdout 的 torch_complex 提示、pydub warning 不是这个终止异常。
保存 imports.modules.json 为 1,295,635 B / ee5f5ee1a9bfddf8543503db7b34651eb5d50a856632acd5d1de9a7058bfad9c。
完整 10,027 模块中 google* 有 83 个，google.colab 及其子模块为 0；余者主要是 protobuf/google-auth/google-api-core。这里只观察名称/路径，不据此宣布后续来源已通过。
bootstrap 通过，安装实际退出 0，科学 worker 实际退出 1。真实 T4 已观测；来源阶段为 provenance_imported，imports_closure 没有成功返回。
native_abi、meta、checkpoint、text loop 在失败点之后，未到达；原 summary actual_requests/actual_backbone_forwards 的 null 不填为 0。
原 RESULT 的 frontend_calls=0、neural_calls_before_ready=0、optimizer_updates=0、weight_files_written=0、cleanup_errors=[]。3 次 rapidfuzz native 检查单列，不能称全部启动零 native 工作。
官方 wheel 117 次 HTTP 尝试末次 404，wire_bytes=2,554,082,265；不含另记的固定 Torch wheel。worker 158.301539279 秒，owned 外层归档前 173.641656238 秒，均不是模型延迟。
源码/输入首末相同；closure observations=[]，不能把 10,241 个已知文件说成整个 loaded closure 成功。

## 官方源与未知边界

实际读取固定 googlecolab/colabtools commit b82964b68358d9e6304689cc3db59b5e035a88ad：
https://github.com/googlecolab/colabtools/blob/b82964b68358d9e6304689cc3db59b5e035a88ad/google/__init__.py
https://github.com/googlecolab/colabtools/blob/b82964b68358d9e6304689cc3db59b5e035a88ad/setup.py
setup.py 明确 google-colab/1.0.0，但这不是本机整个包的字节证明。
官方 namespace 为 774 B，SHA256 c2ae5d4e8e9c6e95ab2b0ffaa19dbb5ebcaf85f78743452b4d0f8d215ce9be02，Git blob ad2916be4ab6255dc8d87961ef621679f501c4f6；仅执行 pkgutil namespace 扩展。
旧归档没有 provider 该文件的正文/文件哈希，因此当前不能断言现场字节匹配。候选只在下一实际观测逐字核同后准入；不同仍失败。
不把 provider RECORD 自述、版本名或 root-owned 权限当作独立官方证明；也不从一次 404 推断所有时间的 PyPI 状态。

## 最小代码与范围

唯一改变 loaded_closure.py，旧 26,034 B / 99daa274f821bfa23846c3bd71af15203ecf2d7702ee671cd5bd457800693e5d 原样保留。
新增固定官方源 pin 与 _official_google_namespace。只有原第三方文件分支的 module_name 恰为 google 才进入，且全部同时要求：
- filename 与 resolve 后路径恰为既定 google/__init__.py；owner 索引仅 google-colab，实际 metadata 名/版本恰为 google-colab/1.0.0。
- owner 根恰为既定 dist-packages 解析路径；文件普通、无链接、uid=0、不可组/其他写、大小恰 774。
- 沿原 _remember/identity 完整哈希和稳定 stat 门，与官方固定 SHA 相同。
- 第一次准入仍须 fetch=True；来源网络关闭后首次出现者拒绝。
新 official_source_members 仅记一个文件，并明确 whole_distribution_verified=false；不向 wheels.cache 或 distributions 填 google-colab。
其它 google.*、google.colab.*、所有其它文件保持完整 wheel/RECORD 门。无新增下载 fallback、host、安装、模块替换或 namespace shadow。
原 Torch 虚拟 owner、native maps/device、ABI、checkpoint、1260 keys、80 forwards、30 inputs、所有费用/时限均不改。
这是单文件的官方仓库来源路径，未验证整个 provider 包；旧整体 gate 的其它规则仍有效。

## 有限资格与交付边界

check_google_namespace.py 预固定 18 情形（1 接受/17 拒绝）；每项输入/预期异常见源码 CASES 与 QUALIFICATION_PROTOCOL。
通过 AST 提取新增方法，用模拟 path/stat/owner 与固定官方字节；不运行 google 初始化器、不访问 provider 文件、不 import Torch/模型、不联网。
它不证明完整 LoadedClosure、现场实际 SHA、ABI 或模型成功。候选只在审阅/发布后由 root 执行；现在没有通过记录。
任何 mkdir/open/末尾 RESULT 写入也可能失败；外部真实退出/stderr/可得部分原件承担此 I/O 边界。首失败停止，不自动重试或改门。
下一完整运行若字节不符、出现未验证 google.colab 子模块或其它门失败，保留失败；本候选不保证下轮成功，不改旧 failed/null 原件。
