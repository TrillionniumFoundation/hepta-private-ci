# 正常格式化完成，收取最终源码

just fmt 的 ROG job 1a2c477c1f6-49c7-1ba0a 已成功，H0、双空流及第二次EOF完整。原formatter成功时静默，不能从空stdout推断未选择文件；选择逻辑及真实13路径已单独审阅。

后继capture读取真实seed HEAD、scoped index、相对已测试index和seed的完整diff、所有改变/未跟踪路径，以及13准备路径、五个runner合同、两个原owner源码共20个已知文件。保留原始UTF8和SHA/Git身份；任何额外改变也完整捕获。不会运行测试或修改源码。git write-tree读取当前index树，可能维护Git元数据；不承诺Git元数据零写。

完整capture另写在任务根、通过gzip/base64传回，压缩前后大小和SHA均保存。最终是否与已测源码相同只依实际capture判断。
