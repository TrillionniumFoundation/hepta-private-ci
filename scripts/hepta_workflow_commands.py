"""Inspect declared executable workflow scalars, not prose; not a CI pass receipt.

Only plain/literal/folded run scalars and repository-local composite actions are
supported. Remote actions are opaque. Runtime conditions are not evaluated here.
"""

from pathlib import Path
import re
import shlex


def workflow_commands(text: str) -> list[list[str]]:
    """Read executable run scalars used by this workflow, not comments or labels.

    This deliberately supports the workflow's plain, literal and folded run
    forms. It does not interpret arbitrary shell/YAML programs as proof of tests.
    """
    lines = text.splitlines()
    commands = []
    index = 0
    while index < len(lines):
        match = re.fullmatch(r"(\s*)(?:-\s+)?run:\s*(.*)", lines[index])
        index += 1
        if not match:
            continue
        indent, scalar = match.groups()
        if scalar in ("|", "|-", "|+", ">", ">-", ">+"):
            block = []
            while index < len(lines):
                line = lines[index]
                if line.strip() and len(line) - len(line.lstrip()) <= len(indent):
                    break
                block.append(line.strip())
                index += 1
            scalar = (" " if scalar.startswith(">") else "\n").join(block)
        for line in scalar.replace("\\\n", " ").splitlines():
            try:
                tokens = shlex.split(line, comments=True)
            except ValueError:
                continue
            if tokens:
                commands.append(tokens)
    return commands


def declared_commands(
    text: str, root: Path, stack: tuple[Path, ...] = ()
) -> list[list[str]]:
    """Expand local actions outside run scalars; reject cycles and path escapes."""
    if len(stack) >= 16:
        raise ValueError("local action nesting limit")
    commands = workflow_commands(text)
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        run = re.fullmatch(r"(\s*)(?:-\s+)?run:\s*([|>][-+]?)", line)
        if run:
            while index < len(lines):
                child = lines[index]
                if child.strip() and len(child) - len(child.lstrip()) <= len(run[1]):
                    break
                index += 1
            continue
        use = re.fullmatch(r"\s*(?:-\s+)?uses:\s*(\./[^\s#]+)\s*(?:#.*)?", line)
        if not use:
            continue
        directory = (root / use[1]).resolve()
        if not directory.is_relative_to(root.resolve()):
            raise ValueError("local action outside repository")
        candidates = [directory / name for name in ("action.yml", "action.yaml")]
        present = [path for path in candidates if path.is_file()]
        if len(present) != 1:
            raise ValueError("local action missing or ambiguous")
        path = present[0].resolve()
        if not path.is_relative_to(root.resolve()) or path in stack:
            raise ValueError("local action cycle or path escape")
        action = path.read_text(encoding="utf-8")
        if not re.search(r"^\s+using:\s*composite\s*$", action, re.M):
            raise ValueError("unsupported local action execution profile")
        commands.extend(declared_commands(action, root, (*stack, path)))
    return commands


def verify_synthetic_merge(text: str, root: Path) -> None:
    """Resolve the shared action before checking actual merge-construction commands."""
    commands = declared_commands(text, root)
    # These are declared shell invocations; comments, names and echo output are
    # not executable evidence. Behavioral tests exercise the shared action.
    lines = [
        " ".join(command)
        for command in commands
        if command[0] not in {"echo", "printf", "true"}
    ]
    merge_tree = any(
        re.match(
            r"(?:git |[A-Z_][A-Z0-9_]*=\$\(git )merge-tree --write-tree(?: |$)", line
        )
        for line in lines
    )
    commit_tree = any(
        line.startswith("git commit-tree ")
        or re.match(r"[A-Z_][A-Z0-9_]*=\$\(printf .* \| git commit-tree ", line)
        for line in lines
    )
    if not merge_tree or not commit_tree:
        raise ValueError("missing executable merge-tree/commit-tree construction")


def verify_owner_self_tests(registries: list[dict], root: Path) -> None:
    """Each subordinate self-test must run in its owner workflow, not twice globally."""
    for registry in registries:
        validator = shlex.split(registry["validator"])
        if (
            len(validator) != 3
            or validator[0] != "python3"
            or validator[-1] != "verify"
        ):
            raise ValueError("unsupported subordinate validator command")
        path = (root / registry["workflow"]).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError("subordinate workflow missing or outside repository")
        expected = [*validator[:-1], "self-test"]
        commands = declared_commands(path.read_text(encoding="utf-8"), root)
        if expected not in commands:
            raise ValueError(
                f"owner workflow {registry['workflow']} must invoke {' '.join(expected)}"
            )


def load_workflow(text: str) -> dict:
    """Parse workflow data without YAML key coercion, duplicate keys or recursion.

    Parsing is not approval of arbitrary commands. Callers separately validate
    event, credential and runner envelopes; normal source review still applies.
    """
    import yaml

    if len(text.encode("utf-8")) > 262144:
        raise ValueError("workflow input exceeds 256 KiB")
    try:
        node = yaml.compose(text, Loader=yaml.BaseLoader)
    except yaml.YAMLError as error:
        raise ValueError(f"invalid workflow YAML: {error}") from error
    budget = 16384
    active = set()

    def convert(value, depth=0):
        nonlocal budget
        budget -= 1
        if budget < 0 or depth > 64 or id(value) in active:
            raise ValueError("workflow nesting or alias expansion exceeds bounds")
        active.add(id(value))
        try:
            if isinstance(value, yaml.ScalarNode):
                if value.tag not in {
                    "tag:yaml.org,2002:str",
                    "tag:yaml.org,2002:null",
                    "tag:yaml.org,2002:bool",
                    "tag:yaml.org,2002:int",
                }:
                    raise ValueError("unsupported workflow scalar tag")
                return value.value
            if isinstance(value, yaml.SequenceNode):
                return [convert(item, depth + 1) for item in value.value]
            if isinstance(value, yaml.MappingNode):
                result = {}
                for key, item in value.value:
                    key = convert(key, depth + 1)
                    if not isinstance(key, str) or key in result or key == "<<":
                        raise ValueError("duplicate or ambiguous workflow key")
                    result[key] = convert(item, depth + 1)
                return result
            raise ValueError("invalid workflow node")
        finally:
            active.remove(id(value))

    result = convert(node)
    if not isinstance(result, dict):
        raise ValueError("workflow must be an object")
    return result


def workflow_jobs(document: dict) -> dict[str, dict]:
    """Return validated executable jobs from an already parsed workflow."""
    jobs = document.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        raise ValueError("workflow jobs must be a nonempty object")
    if any(
        not isinstance(name, str) or not isinstance(job, dict)
        for name, job in jobs.items()
    ):
        raise ValueError("workflow job entries must be named objects")
    return jobs


def workflow_job(document: dict, name: str) -> dict:
    try:
        return workflow_jobs(document)[name]
    except KeyError as error:
        raise ValueError(f"missing workflow job: {name}") from error


def workflow_steps(document: dict, job_name: str) -> list[dict]:
    steps = workflow_job(document, job_name).get("steps")
    if (
        not isinstance(steps, list)
        or not steps
        or any(not isinstance(step, dict) for step in steps)
    ):
        raise ValueError(f"workflow job {job_name} must contain object steps")
    return steps


def _unique_step(document: dict, job_name: str, key: str, value: str) -> dict:
    matches = [
        step for step in workflow_steps(document, job_name) if step.get(key) == value
    ]
    if len(matches) != 1:
        raise ValueError(
            f"workflow job {job_name} requires one step with {key}={value!r}"
        )
    return matches[0]


def workflow_step_by_id(document: dict, job_name: str, step_id: str) -> dict:
    return _unique_step(document, job_name, "id", step_id)


def workflow_run(step: dict) -> str:
    value = step.get("run")
    if not isinstance(value, str) or not value.strip():
        raise ValueError("workflow step has no executable run scalar")
    return value if value.endswith("\n") else value + "\n"
