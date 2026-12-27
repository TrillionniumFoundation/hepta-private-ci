"""A readout knows only the authorized template and already confirmed entry-method pairs."""


class Rule:
    def __init__(self, mode):
        if mode not in ("H", "S", "R", "Q"):
            raise ValueError("feedback mode")
        self.mode = mode
        self.clear()

    def clear(self):
        self.basis = {}
        self.shift = 0
        self.halt = False

    def read(self, entry, prior):
        if self.halt:
            return None
        base = self.basis.get(entry) if self.mode in "RQ" else prior[entry]
        return None if base is None else (base+self.shift) % 6

    def confirmed(self, entry, method, prior):
        if self.mode == "R":
            self.basis[entry] = method
        elif self.mode == "Q":
            if entry in self.basis:
                self.shift = (method-self.basis[entry]) % 6
            else:
                self.basis[entry] = method
        elif self.mode == "H":
            self.shift = (method-prior[entry]) % 6
        elif method != prior[entry]:
            self.halt = True
