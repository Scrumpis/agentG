# Batch 2 runs invalidated by the usage limit

These 51 runs (15 Sonnet runs, mostly rep 2, and all 36 Haiku pasted-context runs)
failed with "You've hit your 5-hour limit" and produced no answers. They were
committed in 07c5acc, then rerun with `run.py --only-invalid`, which replaced
them in `evals/results/behavioral/`. They are restored here unchanged from
07c5acc so that invalid trials stay on record.
