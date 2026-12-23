"""Predeclared exact public kernels; construction is not a hidden-state oracle."""
from fractions import Fraction as F
from public_model import Action, Node, Outcome, Profile


def edge(p, receipt, charge, duration, flow, child):
    return (p, receipt, charge, duration, flow, child)


def action(name, *edges, stop=False):
    return (name, stop, tuple(edges))


def state(mask, *actions, view=()):
    return dict(mask=mask, actions=tuple(actions), view=tuple(view))


def terminal(payoff, view=()):
    return dict(mask=3, actions=(), payoff=payoff, view=tuple(view))


def stop(payoff, charge=F(0), duration=0, view=()):
    return action('stop', edge(F(1), 'settled', charge, duration, -charge,
                              terminal(payoff, view)), stop=True)


def complete(payoff, view=()):
    return state(3, stop(payoff, view=view), view=view)


def build(name, description, budget=F(1), remaining=3, beta=F(1)):
    """Expand frozen syntax only; each public action/receipt extends its history."""
    nodes = {}

    def visit(spec, history, h, available):
        key = 'root'+''.join('/'+a+':'+r for a, r in history)
        actions = []
        for label, is_stop, rows in spec['actions']:
            outcomes = []
            for p, receipt, charge, duration, flow, child_spec in rows:
                child = visit(child_spec, history+((label, receipt),), h-duration, available-charge)
                outcomes.append(Outcome(p, receipt, (charge,), duration, flow, child))
            actions.append(Action(label, is_stop, tuple(outcomes)))
        node = Node(key, history, h, (available,), spec['mask'], 'payoff' in spec,
                    spec['view'], spec.get('payoff'), tuple(actions))
        assert nodes.setdefault(key, node) == node, 'same public receipt must have identical state'
        return key

    root = visit(description, (), remaining, budget)
    return Profile(name, root, tuple(nodes.values()), beta)


def public_u(weight):
    view = ('sigma_u='+str(weight), 'preference_fixed_during_this_profile')
    values = (weight+(1-weight)/2, weight/2+(1-weight))
    return state(3, stop(F(1, 2), view=view), *(action('refine'+str(i),
        edge(F(1), 'done', F(1, 10), 1, -F(1, 10), complete(value, view)))
        for i, value in enumerate(values)), view=view)


def hidden_u():
    view = ('belief_sigma_u=uniform(1/4,3/4)', 'u_not_observed_before_refine')
    choices = []
    for i, values in enumerate(((F(5, 8), F(7, 8)), (F(7, 8), F(5, 8)))):
        settlement = action('stop', *(edge(F(1, 2), 'u_'+label, F(0), 0, F(0),
            terminal(value, view)) for label, value in zip(('low', 'high'), values)), stop=True)
        choices.append(action('refine'+str(i), edge(F(1), 'done', F(1, 10), 1,
            -F(1, 10), state(3, settlement, view=view))))
    return state(3, stop(F(1, 2), view=view), *choices, view=view)


def bit_choice(revealed=None):
    view = ('hidden_bit_uniform',) if revealed is None else ('public_bit='+str(revealed),)
    choices = []
    for guess in (0, 1):
        if revealed is None:
            settlement = action('stop', *(edge(F(1, 2), 'z'+str(z), F(0), 0, F(0),
                terminal(F(int(guess == z)), view)) for z in (0, 1)), stop=True)
            child = state(3, settlement, view=view)
        else:
            child = complete(F(int(guess == revealed)), view)
        choices.append(action('guess'+str(guess), edge(F(1), 'done', F(0), 1, F(0), child)))
    return state(3, *choices, view=view)


def costly_receipt(high_probability):
    return state(0, action('generate',
        edge(1-high_probability, 'low', F(1), 1, -F(1, 10), complete(F(1))),
        edge(high_probability, 'high', F(3), 1, -F(3, 10), complete(F(1)))))


def witness_menu():
    return state(0, action('a', edge(F(1), 'done', F(1), 1, -F(1, 10), complete(F(1, 2)))),
                 action('b', edge(F(1), 'done', F(2), 1, -F(1, 5), complete(F(1)))))


def planning(charge):
    return state(0, action('plan', edge(F(1), 'ready', charge, 1, -charge,
        state(0, action('generate', edge(F(1), 'done', F(1), 1, -F(1), complete(F(1))))))))


def multi_step(weight):
    """H=3 generation/one-refinement menu; hard resource and utility fees differ."""
    def payoff(y):
        return weight*(1-y[0]**2)+(1-weight)*(1-y[1]**2)-(y[0]-y[1])**2/5

    def view(y, refined=False):
        return ('sigma_u='+str(weight), 'y='+str(y), 'refinement_used='+str(refined),
                'preference_fixed; targets=(0,0); no_hidden_state')

    def completion_menu(y):
        refinements = []
        for i in (0, 1):
            changed = tuple(F(0) if j == i else y[j] for j in (0, 1))
            refinements.append(action('refine'+str(i), edge(F(1), 'refined', F(1), 1,
                -F(1, 100), complete(payoff(changed), view(changed, True)))))
        return state(3, stop(payoff(y), view=view(y)), *refinements, view=view(y))

    def sequential(first):
        y = tuple(F(1, 4) if i == first else None for i in (0, 1))
        return state(1 << first, action('gen'+str(1-first), edge(F(1), 'generated', F(1), 1,
            -F(27, 1000), completion_menu((F(1, 4), F(1, 4))))), view=view(y))

    receipts = ((F(1, 2), 'C', (F(1, 2), F(1, 2))),
                (F(1, 4), 'A', (F(1, 2), F(1, 4))),
                (F(1, 4), 'B', (F(1, 4), F(1, 2))))
    return state(0, action('joint', *(edge(p, receipt, F(3, 2), 1, -F(1, 100),
        completion_menu(y)) for p, receipt, y in receipts)), *(action('gen'+str(i),
        edge(F(1), 'generated', F(1), 1, -F(27, 1000), sequential(i))) for i in (0, 1)),
        view=view((None, None)))


def fixtures():
    """Fixed order and literals, declared before any solve or enumeration."""
    reveal_u = state(3, action('observe', *(edge(F(1, 2), label, F(0), 1, F(0),
        public_u(w)) for label, w in (('low', F(1, 4)), ('high', F(3, 4))))))
    reveal_bit = state(3, action('observe', *(edge(F(1, 2), 'z'+str(z), F(0), 1, F(0),
        bit_choice(z)) for z in (0, 1))))
    cannot_complete = state(0, *(action('gen'+str(i), edge(F(1), 'done', F(1), 1,
        -F(1), state(1 << i))) for i in (0, 1)), action('joint', edge(F(1), 'done',
        F(2), 1, -F(2), complete(F(1)))))
    discounted = state(0, action('gen0', edge(F(1), 'first', F(1, 10), 1, -F(1, 10),
        state(1, action('gen1', edge(F(1), 'second', F(1, 5), 1, -F(1, 5), complete(F(1))))))))
    tied = state(0, action('start', edge(F(1), 'ready', F(0), 1, F(0),
        state(0, *(action('option'+str(i), edge(F(1), 'done', F(0), 1, F(0),
            complete(F(1, 2)))) for i in (0, 1))))))
    return (
        build('u_positive', public_u(F(3, 4)), remaining=1),
        build('u_negative', public_u(F(1, 4)), remaining=1),
        build('u_hidden', hidden_u(), remaining=1),
        build('u_revealed', reveal_u),
        build('bit_hidden', bit_choice()),
        build('bit_revealed', reveal_bit),
        build('cannot_complete', cannot_complete, remaining=1),
        build('incomplete_stop', state(1, stop(F(1))), remaining=0),
        build('empty_menu', state(0), remaining=1),
        build('negative_only', state(0, action('generate', edge(F(1), 'done', F(1, 4), 1,
            -F(1, 4), complete(F(0))))), remaining=1),
        build('costly_quarter', costly_receipt(F(1, 4)), budget=F(2), remaining=1),
        build('costly_tiny', costly_receipt(F(1, 1000)), budget=F(2), remaining=1),
        build('costly_zero', costly_receipt(F(0)), budget=F(2), remaining=1),
        build('stop_fee', state(3, stop(F(3, 4), F(1, 10))), remaining=2, beta=F(1, 2)),
        build('stop_no_budget', state(3, stop(F(3, 4), F(1, 10))), budget=F(1, 20),
            remaining=2, beta=F(1, 2)),
        build('stop_overrun', state(3, stop(F(3, 4), F(1, 10), 1)), remaining=0, beta=F(1, 2)),
        build('stop_duration', state(3, stop(F(3, 4), F(1, 10), 1)), remaining=2, beta=F(1, 2)),
        build('already_committed', terminal(F(3, 4)), budget=F(0), remaining=2, beta=F(1, 2)),
        build('completed_h0_stop', state(3, stop(F(3, 4), F(1, 10))), budget=F(1, 10),
            remaining=0, beta=F(1, 2)),
        build('discounted_path', discounted, beta=F(1, 2)),
        build('witness_b1', witness_menu(), budget=F(1), remaining=1),
        build('witness_b2', witness_menu(), budget=F(2), remaining=1),
        build('planning_paid', planning(F(1, 4))),
        build('planning_omitted_counterexample', planning(F(0))),
        build('downstream_tie', tied),
        build('generation_quarter', multi_step(F(1, 4)), budget=F(3), beta=F(9, 10)),
        build('generation_half', multi_step(F(1, 2)), budget=F(3), beta=F(9, 10)),
        build('generation_threequarter', multi_step(F(3, 4)), budget=F(3), beta=F(9, 10)),
    )
