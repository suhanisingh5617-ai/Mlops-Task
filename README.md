# T0 - ML/MLOps Engineering Internship Assessment

A minimal MLOps-style batch job that loads OHLCV data, computes a rolling mean
on `close`, generates a binary trading signal, and writes structured metrics
and logs. Built for reproducibility, observability, and deployment readiness.

## Project Structure

```
mlops-task/
├── run.py              # Main pipeline script
├── config.yaml          # Config (seed, window, version)
├── data.csv             # Input OHLCV data (10,000 rows)
├── requirements.txt      # Python dependencies
├── Dockerfile            # Container definition
├── metrics.json          # Sample output from a successful run
├── run.log               # Sample log from a successful run
└── README.md
```

## Local Run Instructions

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Run the pipeline:
   ```
   python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
   ```

3. Check outputs:
   - `metrics.json` — structured metrics (see example below)
   - `run.log` — detailed run log

## Docker Build/Run Commands

Build the image:
```
docker build -t mlops-task .
```

Run the container:
```
docker run --rm mlops-task
```

The container runs the pipeline against the bundled `data.csv` and
`config.yaml`, writes `metrics.json` and `run.log` inside the container,
and prints the final metrics JSON to stdout. Exit code is `0` on success
and non-zero on failure.

## Config (`config.yaml`)

```yaml
seed: 42
window: 5
version: "v1"
```

## Processing Logic

1. Load and validate `config.yaml` (checks `seed`, `window`, `version`).
2. Set the random seed for reproducibility.
3. Load and validate `data.csv` (checks file exists, is non-empty,
   parses as CSV, and contains a `close` column).
4. Compute a rolling mean on `close` using `window` from config.
   The first `window - 1` rows have no full window and are excluded
   from signal computation (via `min_periods=window`, then dropped).
5. Generate a binary signal per row: `1` if `close > rolling_mean`,
   else `0`.
6. Compute metrics: `rows_processed`, `signal_rate` (mean of signal),
   and `latency_ms` (total runtime).
7. Write `metrics.json` (always, success or error) and detailed logs
   to `run.log`.

## Example `metrics.json` (success)

```json
{
  "version": "v1",
  "rows_processed": 9996,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 42,
  "seed": 42,
  "status": "success"
}
```

Note: `rows_processed` is 9,996 because the first `window - 1 = 4` rows
of the 10,000-row dataset don't have a complete 5-row rolling window and
are excluded from signal computation, as allowed by the spec.

## Example `metrics.json` (error)

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Missing required column: 'close'"
}
```

## Error Handling

The pipeline validates and cleanly reports on:
- Missing input file
- Invalid CSV format
- Empty input file
- Missing required `close` column
- Invalid or incomplete config structure

In all error cases, `metrics.json` is still written (with `status: "error"`
and a descriptive `error_message`), and the process exits with a non-zero
exit code.

## Logging

`run.log` includes:
- Job start timestamp
- Config loaded + validated (seed/window/version)
- Rows loaded
- Processing steps (rolling mean, signal generation)
- Metrics summary
- Job end + status
- Any exceptions / validation errors