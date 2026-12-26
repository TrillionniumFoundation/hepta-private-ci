# V2 incremental type correction

V1 is preserved. The actual retained SciPy status=3 JSON contains active_mask [0.0,...,0.0], not Python integers. V2 permits finite exact -1/0/1 numeric entries as int or float, excludes bool, and retains all coordinate/boundary checks. No original science artifact, float calculation, parameter value, threshold or baseline code is changed. No scientific or checker code was executed during this static preparation.
