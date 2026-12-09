"""Complete finite control models and exact flows for deployed integer tables."""

from fractions import Fraction
import math


BITS = 48
DENOMINATOR = 1 << BITS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(type(value) is str, "Rational model values must be canonical strings")
    result = Fraction(value)
    require(str(result) == value, "Noncanonical rational value")
    return result


class Action:
    def __init__(self, value):
        common = {"name", "cost", "reference"}
        require(
            set(value) in (common | {"terminal"}, common | {"transitions"}),
            "Action must declare exactly one terminal or chance successor",
        )
        self.name = value["name"]
        require(type(self.name) is str and self.name, "Empty action name")
        self.cost = rational(value["cost"])
        self.reference = rational(value["reference"])
        require(
            self.cost >= 0 and self.reference > 0,
            "Negative cost or nonpositive reference",
        )
        self.terminal = value.get("terminal")
        self.transitions = ()
        if "terminal" in value:
            require(
                type(self.terminal) is int and self.terminal >= 0,
                "Invalid terminal index",
            )
        else:
            rows = value["transitions"]
            require(type(rows) is list and rows, "Empty chance population")
            require(
                all(set(row) == {"child", "probability"} for row in rows),
                "Unknown chance fields",
            )
            self.transitions = tuple(
                (row["child"], rational(row["probability"])) for row in rows
            )
            require(
                all(type(key) is str and p >= 0 for key, p in self.transitions),
                "Invalid chance successor or probability",
            )
            require(
                len({key for key, _ in self.transitions}) == len(rows),
                "Duplicate chance successor",
            )
            require(
                sum(p for _, p in self.transitions) == 1,
                "Chance probabilities do not sum to one",
            )


class Node:
    def __init__(self, value):
        require(set(value) == {"key", "depth", "actions"}, "Unknown node fields")
        self.key, self.depth = value["key"], value["depth"]
        require(type(self.key) is str and self.key, "Empty node key")
        require(type(self.depth) is int and self.depth >= 0, "Invalid node depth")
        require(
            type(value["actions"]) is list and value["actions"],
            "Empty legal action set",
        )
        self.actions = tuple(Action(row) for row in value["actions"])
        self.names = tuple(action.name for action in self.actions)
        require(len(set(self.names)) == len(self.names), "Duplicate legal action")
        require(
            sum(action.reference for action in self.actions) == 1,
            "Reference row does not sum to one",
        )


class FiniteModel:
    def __init__(self, value):
        require(
            set(value)
            == {
                "schema",
                "root",
                "initial_cost",
                "cost_coefficient",
                "temperature",
                "terminal_labels",
                "nodes",
            },
            "Unknown finite model fields",
        )
        require(
            value["schema"] == "hepta.general-history-law.finite-model.v1",
            "Model schema differs",
        )
        self.root = value["root"]
        self.initial_cost = rational(value["initial_cost"])
        self.cost_coefficient = rational(value["cost_coefficient"])
        self.temperature = rational(value["temperature"])
        require(
            self.initial_cost >= 0
            and self.cost_coefficient >= 0
            and self.temperature > 0,
            "Costs must be nonnegative and temperature positive",
        )
        self.terminals = tuple(value["terminal_labels"])
        require(
            self.terminals and all(type(x) is str and x for x in self.terminals),
            "Terminal mean labels must be nonempty",
        )
        require(
            len(set(self.terminals)) == len(self.terminals),
            "Duplicate terminal mean label",
        )
        self.nodes = tuple(Node(row) for row in value["nodes"])
        self.by_key = {node.key: node for node in self.nodes}
        require(
            len(self.nodes) == len(self.by_key) and self.root in self.by_key,
            "Duplicate node or absent root",
        )
        require(
            self.nodes[0].key == self.root and self.nodes[0].depth == 0,
            "The root must be the first node at depth zero",
        )
        require(
            list(self.nodes)
            == sorted(self.nodes, key=lambda node: (node.depth, node.key)),
            "Nodes must be in the declared canonical topological order",
        )
        structural = {self.root}
        used_terminals = set()
        for node in self.nodes:
            require(node.key in structural, "Structurally disconnected node")
            for action in node.actions:
                if action.terminal is not None:
                    require(
                        action.terminal < len(self.terminals),
                        "Terminal index outside complete population",
                    )
                    used_terminals.add(action.terminal)
                else:
                    for child, _ in action.transitions:
                        require(
                            child in self.by_key
                            and self.by_key[child].depth > node.depth,
                            "Missing successor or nonacyclic depth",
                        )
                        structural.add(child)
        require(
            structural == set(self.by_key), "Incomplete structural successor population"
        )
        require(
            used_terminals == set(range(len(self.terminals))),
            "Unrepresented terminal mean label",
        )
        for node in self.nodes:
            for action in node.actions:
                action.float_cost = float(action.cost)
                action.float_objective_cost = float(self.cost_coefficient * action.cost)
                action.float_reference = float(action.reference)
                action.float_transitions = tuple(
                    (key, float(p)) for key, p in action.transitions
                )

    def validate_policy(self, policy):
        require(
            set(policy) == set(self.by_key),
            "Policy must cover every node, including zero occupancy",
        )
        for node in self.nodes:
            row = policy[node.key]
            require(
                len(row) == len(node.actions)
                and all(isinstance(p, Fraction) and p >= 0 for p in row),
                "Invalid complete rational policy row",
            )
            require(sum(row) == 1, "Policy row does not sum exactly to one")

    def reference_policy(self):
        return {
            node.key: tuple(action.reference for action in node.actions)
            for node in self.nodes
        }

    def decode_integer_policy(self, table):
        require(
            set(table) == {"schema", "bits", "denominator", "rows"},
            "Unknown policy table fields",
        )
        require(
            table["schema"] == "hepta.general-history-law.integer-policy.v1"
            and table["bits"] == BITS
            and table["denominator"] == str(DENOMINATOR),
            "Deployment integer alphabet changed",
        )
        require(set(table["rows"]) == set(self.by_key), "Incomplete deployed table")
        result = {}
        for node in self.nodes:
            row = table["rows"][node.key]
            require(
                set(row) == {"actions", "numerators"}
                and row["actions"] == list(node.names),
                "Deployment action order changed",
            )
            weights = row["numerators"]
            require(
                len(weights) == len(node.actions)
                and all(type(v) is int and 0 <= v <= DENOMINATOR for v in weights)
                and sum(weights) == DENOMINATOR,
                "Invalid exact integer row",
            )
            result[node.key] = tuple(Fraction(v, DENOMINATOR) for v in weights)
        self.validate_policy(result)
        return result

    def quantize(self, proposal):
        require(set(proposal) == set(self.by_key), "Incomplete float proposal")
        rows = {}
        for node in self.nodes:
            row = proposal[node.key]
            require(
                len(row) == len(node.actions)
                and all(math.isfinite(v) and v >= 0 for v in row),
                "Invalid float policy proposal",
            )
            exact = [Fraction(float(v)) for v in row]
            total = sum(exact)
            require(total > 0 and len(exact) <= DENOMINATOR, "Unquantizable policy")
            # Reserve one unit for each legal action; the final certificate evaluates this table.
            scaled = [(DENOMINATOR - len(exact)) * v / total for v in exact]
            floors = [v.numerator // v.denominator for v in scaled]
            weights = [1 + v for v in floors]
            remaining = DENOMINATOR - sum(weights)
            order = sorted(
                range(len(exact)), key=lambda i: (-(scaled[i] - floors[i]), i)
            )
            for i in order[:remaining]:
                weights[i] += 1
            require(
                sum(weights) == DENOMINATOR and min(weights) >= 1,
                "Integer rounding failed",
            )
            rows[node.key] = {"actions": list(node.names), "numerators": weights}
        table = {
            "schema": "hepta.general-history-law.integer-policy.v1",
            "bits": BITS,
            "denominator": str(DENOMINATOR),
            "rows": rows,
        }
        self.decode_integer_policy(table)
        return table

    def exact_flow(self, policy):
        self.validate_policy(policy)
        occupancy = {node.key: Fraction() for node in self.nodes}
        occupancy[self.root] = Fraction(1)
        terminal = [Fraction() for _ in self.terminals]
        cost, rows = self.initial_cost, []
        for node in self.nodes:
            node_mass = occupancy[node.key]
            action_rows = []
            for action, probability in zip(node.actions, policy[node.key]):
                mass = node_mass * probability
                cost += mass * action.cost
                if action.terminal is not None:
                    terminal[action.terminal] += mass
                else:
                    for child, chance in action.transitions:
                        occupancy[child] += mass * chance
                action_rows.append(
                    {
                        "action": action.name,
                        "probability": str(probability),
                        "occupancy": str(mass),
                    }
                )
            rows.append(
                {
                    "key": node.key,
                    "depth": node.depth,
                    "occupancy": str(node_mass),
                    "actions": action_rows,
                }
            )
        require(
            sum(terminal) == 1 and min(terminal) >= 0, "Terminal law is not normalized"
        )
        return tuple(terminal), cost, occupancy, rows

    def float_flow(self, policy):
        occupancy = {node.key: 0.0 for node in self.nodes}
        occupancy[self.root] = 1.0
        terminal = [0.0 for _ in self.terminals]
        cost = float(self.initial_cost)
        for node in self.nodes:
            for action, probability in zip(node.actions, policy[node.key]):
                mass = occupancy[node.key] * probability
                cost += mass * action.float_cost
                if action.terminal is not None:
                    terminal[action.terminal] += mass
                else:
                    for child, chance in action.float_transitions:
                        occupancy[child] += mass * chance
        require(
            all(math.isfinite(v) and v >= 0 for v in terminal)
            and abs(sum(terminal) - 1) <= 1e-10,
            "Diagnostic float flow failed",
        )
        return terminal, cost

    def float_soft_policy(self, terminal_values):
        require(
            len(terminal_values) == len(self.terminals),
            "Terminal reward population changed",
        )
        values, policy = {}, {}
        temperature = float(self.temperature)
        for node in reversed(self.nodes):
            q = []
            for action in node.actions:
                continuation = (
                    terminal_values[action.terminal]
                    if action.terminal is not None
                    else sum(p * values[child] for child, p in action.float_transitions)
                )
                q.append(action.float_objective_cost + continuation)
            if len(q) == 1:
                policy[node.key], values[node.key] = (1.0,), q[0]
                continue
            shift = min(q)
            weights = [
                action.float_reference * math.exp(-(value - shift) / temperature)
                for action, value in zip(node.actions, q)
            ]
            total = sum(weights)
            require(math.isfinite(total) and total > 0, "Diagnostic soft-min failed")
            policy[node.key] = tuple(value / total for value in weights)
            values[node.key] = shift - temperature * math.log(total)
        return policy, values[self.root] + float(
            self.cost_coefficient * self.initial_cost
        )
