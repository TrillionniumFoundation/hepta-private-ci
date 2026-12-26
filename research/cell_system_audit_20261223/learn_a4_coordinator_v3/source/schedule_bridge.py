"""Fixed role-bound batch enumeration; no random draw or model call."""
from bindings import require
from curator_inputs import Window
from training_binding import TrainingRole, TrainingBatch, batches

def training_batches(training, schedule_pin, seed, generation, epoch, arm):
    require(type(training) is TrainingRole, "whole original T1/G2 file, not naked row list")
    return batches(training, schedule_pin, seed, generation, epoch, arm)

def evaluation_chunks(windows):
    require(type(windows) is list and 1 <= len(windows) <= 1152
            and all(type(row) is Window and row.target is None for row in windows),
            "actual complete label-free evaluation role")
    return [windows[i:i+64] for i in range(0, len(windows), 64)]
