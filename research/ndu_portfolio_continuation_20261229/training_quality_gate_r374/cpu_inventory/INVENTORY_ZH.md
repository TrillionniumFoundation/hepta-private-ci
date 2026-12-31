# Colab CPU 训练迁移前的只读环境清单

普通HeptaRuntime请求 `ndu-r374-cpu-environment-282018-colab-v1` 已执行、收集并释放，H退出0、双EOF、provider stopped=true。第一次plan遇到ACCOUNT_OR_REQUEST_BUSY，没有形成科学执行；第二次正常plan成功。未绕过占用检查。

固定观测为Python3.13.18、SOABI cpython-313-x86_64-linux-gnu、NumPy2.4.6、Torch2.14.1+cpu及所列torch/version.py身份。程序只读取元数据和version.py，不import Torch，0模型/训练/native调用。这是环境清单，尚非Torch迁移或新训练资格；新合同将预先冻结版本并在训练前保存独立迁移结果。
