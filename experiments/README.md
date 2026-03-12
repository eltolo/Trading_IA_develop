# Experiments

## Rules

- Every strategy must start as a falsifiable hypothesis.
- Each hypothesis must have economic or microstructural rationale.
- Every test must report in-sample, out-of-sample, and walk-forward.
- Every metric includes costs, slippage, and rollover (set rollover to 0 for cash equities).

## Files

- `hypothesis_template.yaml`: use this as a starting point.
- `run_experiment.py`: runs IS/OOS/WF and writes a CSV summary.

## Example

```
python scripts/run_experiment.py --config experiments/hypothesis_template.yaml
```
