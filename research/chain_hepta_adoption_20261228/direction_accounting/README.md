# Fixed disagreement decisions

Run the public-source study with python3 select331.py in a fresh location. The input selector always downloads the pinned UCI archive. Its complete study function is unchanged from subject_choice/select324.py. Inspect the stage inside the returned select331.b64. A process exit alone does not imply study completion.

The independent count analysis consumes a completed P335-v1 output instead. Run python3 -ISBO directions.py PATH_TO_SELECT335_B64 and python3 -ISBO test_directions.py. These calculations do not fit any models.

There are three cases with exactly two equal votes. In order, they are R=X, F=X and F=R. Use one bit to select the alternative to F in each case. Use a fixed tie arm for three distinct predictions. Each directional replacement gains a correct classification in its destination class for each recorded correction and loses one in its origin class for each recorded loss. Summing over disjoint directions recovers both class and subject totals, starting from the observed tie arm. F, R and X respectively already select replacements in masks 0, 3 and 5. Subtract those before adding the desired mask. Mask 1 implements majority voting.

This enumerates 24 post-hoc rules on the same public development panels. All quality limits refer to observed data. The calculation excludes deployment cost and cannot establish a quality improvement on another population.
