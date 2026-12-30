"""Fixed control using the same lexical alignment, threshold and HIA head."""
from pixel_policy import read


def predict(instruction, screens):
    return read(instruction, screens, "reset")
