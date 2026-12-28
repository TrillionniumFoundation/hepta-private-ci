"""Score all categorical keys once and execute on the returned Rust logits."""
from collections import Counter

import numpy as np

from moments import native
from prefix import Q, root
from .simulator import K, ROLES, check


class Cache:
    def __init__(self,binary):
        self.binary = binary
        self.cache = {}
        self.heads = []
        self.sizes = Counter()

    def score(self,outputs):
        width = len(outputs)
        key = tuple(map(int,outputs))
        if key not in self.cache:
            # Uniform one-hot encoder. The routing lookup is a separate table.
            expected = Q*np.eye(K,dtype=np.int64)[outputs]
            rows = np.column_stack((expected.T,np.zeros(K,dtype=np.int64)))
            packet = dict(rows=rows.tolist(),features=(np.eye(width,dtype=np.int64)*Q).tolist(),
                          encoder=root(["composition-basis",width]))
            result = native(self.binary,packet)
            actual = np.asarray(result["logits"],dtype=np.int64)
            check(np.array_equal(expected,actual),"wrong CellHeadV1 score")
            self.cache[key] = actual
            self.heads.append(result["head"])
            self.sizes[width] += 1
        return self.cache[key]

    def bank(self,model):
        check(len(model.maps)<=ROLES,"too many groups")
        pad = np.tile(np.arange(K),(ROLES-len(model.maps),1))
        table = np.vstack((model.maps,pad))
        bank = np.stack([self.score(row) for row in table])
        single = self.score(table.reshape(-1)).reshape(ROLES,K,K)
        check(np.array_equal(bank,single),"single and modular disagree")
        return bank.argmax(axis=-1)[model.index],single.argmax(axis=-1)[model.index]

    def head(self,model):
        check(len(model.maps) in (ROLES,K),"unexpected single width")
        logits = self.score(model.maps.reshape(-1))
        return logits.argmax(axis=1).reshape(-1,K)[model.index]

    def audit(self):
        return dict(widths={str(k):v for k,v in sorted(self.sizes.items())},
                    heads=len(self.heads),logits=sum(k*v*K for k,v in self.sizes.items()),
                    digest=root(sorted(self.heads)))
