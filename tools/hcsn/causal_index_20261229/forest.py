"""Append-only parent forest, with dynamic root-path aggregates.

One node per accepted slot write. The immutable previous pointer describes the
actual history. The parent, left and right links form a disposable link-cut tree
with splay auxiliary trees. We never cut or change the represented root.
"""
class Node:
    __slots__ = "previous", "parent", "left", "right", "value", "first", "last"

    def __init__(self, previous, index):
        self.parent = self.previous = previous
        self.left = self.right = None
        self.value = self.first = self.last = index

    def pull(self):
        left, right = self.left, self.right
        self.first = (left and left.first) or self.value or (right and right.first) or 0
        self.last = (right and right.last) or self.value or (left and left.last) or 0

    def aux_root(self):
        p = self.parent
        return p is None or (p.left is not self and p.right is not self)

    def rotate(self):
        p = self.parent
        g = p.parent
        if not p.aux_root():
            if g.left is p:
                g.left = self
            else:
                g.right = self
        if self is p.left:
            p.left = self.right
            if p.left:
                p.left.parent = p
            self.right = p
        else:
            p.right = self.left
            if p.right:
                p.right.parent = p
            self.left = p
        self.parent, p.parent = g, self
        p.pull()
        self.pull()

    def splay(self):
        while not self.aux_root():
            p = self.parent
            if not p.aux_root():
                same = (p.left is self) == (p.parent.left is p)
                (p if same else self).rotate()
            self.rotate()

    def erase(self):
        self.splay()
        self.value = 0
        self.pull()

    def bounds(self):
        # Expose exactly the path from represented root to self. The detached
        # right subtree keeps its path-parent link to the current node.
        tail, node = None, self
        while node:
            node.splay()
            node.right = tail
            node.pull()
            tail, node = node, node.parent
        self.splay()
        return self.first, self.last

    def visible(self):
        items = []
        node = self
        while node:
            if node.value:
                items.append(node.value)
            node = node.previous
        items.reverse()
        return items
