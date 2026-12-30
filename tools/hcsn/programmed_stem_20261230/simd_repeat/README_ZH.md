# 光学地址的 CPU 路径复现

保持 optical/LOCK.json 不变。先在仅支持 AVX2 的机器运行 python simd_repeat/probe.py probe，再在支持 AVX512_SKX 的机器运行 python simd_repeat/probe.py。依赖为 NumPy 2.3.5、SciPy 1.17.0。后一台每次启动全新的 Python 进程，控制 NPY_DISABLE_CPU_FEATURES。不同机器的 Python 小版本也有差异，因果对照只用后一台的三个进程。

两次关掉 AVX-512 后均精确重现前一台拒绝的摘要 e2401c10…，正常路径为 87e12fff…。输入栅格、标签相同，3823×384 与 1620×384 两张地址表均变化。这足以在该环境重现拒绝，不能断言每种 CPU 都有相同表现，亦不能从哈希差异推断误分类。保护条件完整保留。正常加载的两条支路对十个自制数字的笔迹和图像均读对，合成语音 2、7、9 读错，三路一致门均拒绝这三条。这个读回只测内部兼容性。
