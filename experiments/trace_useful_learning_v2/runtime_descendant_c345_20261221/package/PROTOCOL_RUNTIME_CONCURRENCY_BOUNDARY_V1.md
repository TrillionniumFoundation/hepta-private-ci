# Runtime concurrency scope

C3 fit holds an exclusive mutable slot borrow across its asynchronous owner reads and numerical solve. The registered C5 wrapper preserves that ownership boundary.

The executed tests qualify ordinary inference tail growth and interleaving between fit capture and later publication/adoption. The original capture is checked as a verified prefix within the same model binding and epoch, while adoption obtains a new current CAS/no-pending observation.

They do not qualify simultaneous execute calls on the same owner while its fit Future is still running. They do not measure cross-Cell concurrency, background-training effects on foreground latency, distributed throughput, or training speed against general backpropagation. These are separate future runtime/performance questions; no additional functional gate is started merely to broaden this statement.
