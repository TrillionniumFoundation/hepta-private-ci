def edit(editor, target, tape):
    axis = 0 if tape[0] < 2 * editor[0] + 1 else 1
    length = 1 if tape[1] < 2 * editor[1] + 1 else 2
    displacement = length if tape[2] else -length
    proposal = list(target)
    candidate = target[axis] + displacement
    proposal[axis] = candidate if 0 <= candidate <= 4 else target[axis] - displacement
    return tuple(proposal)
