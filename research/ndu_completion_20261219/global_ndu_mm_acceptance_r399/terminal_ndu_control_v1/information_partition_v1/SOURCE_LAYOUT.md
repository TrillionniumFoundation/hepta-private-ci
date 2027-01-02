# 精确源重建

SOURCE_INPUTS.json保存原字文件和逐件pin；其中两个原数学核来自既有冻结版本，无修改。MATERIALIZE_SOURCES.py仅复制7个源/输入文件到一个新的指定目录，不运行候选。

示例：python MATERIALIZE_SOURCES.py /absolute/new/source_directory 。之后需按当前实际Python和真实目录重新准备新的独立请求；此说明不授权重放已经完成的 ndu-information 原运行。原执行目录、原冻结和Python身份全部在actual_v1/RETENTION.json及完整归档中保存。

同目录的PREPARE_SOURCE_ONLY.py为本次实际准备源码，保留当时绝对路径。RUN_OWNER.py是本次实际执行的466行完整源；旧contact owner的控制变化只有任务身份、五模块、输入名、资格入口和完成计数，CPU/内存/时间/输出界不变。旧contact actual原件缺失与新信息集完整原件是不同记录，不互相替代。
