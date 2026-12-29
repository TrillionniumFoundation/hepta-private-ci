# 安装目录同步范围

独立 installer 的实际控制流在 work 完成时做一次 deepest-first 全目录批量 fsync，在 finally 中再次按同一有限集合批量同步，然后写 INSTALL_RESULT 并再次同步根目录。它没有逐 source file 重复同步父目录；每个 source file 自身均 fsync。冻结科学 ROOT_SEQUENCE 中“各同步一次”只描述批量阶段，不应解释为整次安装全程仅有一次 directory fsync。实际行为以 INSTALL_SOURCE.py 原字为准，不据该描述作性能主张。此说明不改变科学源或安装代码。
