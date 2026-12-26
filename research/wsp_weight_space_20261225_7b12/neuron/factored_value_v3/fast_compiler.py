"""Preserve the original exact control/Bayes code; replace only linear kernels."""
import compiler
from rational_kernel import Kernel


class Compiler(compiler.Compiler):
    def __init__(self, model, world, context, eta, counts):
        super().__init__(model, world, context, eta, counts)
        self.linear = Kernel(counts)
        self.integer_transitions = tuple(self.linear.matrix(rows) for rows in self.transition)

    def dot(self, mass, vector):
        self.counts['exact_belief_dot_calls'] += 1
        self.counts['exact_belief_dot_multiply_adds'] += sum(bool(x) for x in mass)
        return self.checked(self.linear.dot(mass, vector))

    def advance(self, mass, tick):
        self.counts['exact_forward_matvecs'] += 1
        self.counts['exact_forward_multiply_adds'] += sum(bool(x) for x in mass) * self.n
        return tuple(self.checked(x) for x in self.linear.advance(mass, self.integer_transitions[tick]))
