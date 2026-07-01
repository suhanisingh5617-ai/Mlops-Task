"""
T0 - ML/MLOps Engineering Internship
Task 0 Technical Assessment

Minimal MLOps-style batch job:
- Loads config from YAML
- Reads OHLCV data.csv
- Computes rolling mean on close
- Generates binary signal from close vs rolling mean
- Writes structured metrics JSON + detailed logs
"""

import argparse
import json
import logging
import os
import sys
import time

import numpy as np
import pandas as pd
import yaml


def setup_logging(log_file):
    """Configure logging to write to both file and stdout."""
    logger = logging.getLogger("mlops_task")
    logger.setLevel(logging.DEBUG)
    logger.handlers = []

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_file, mode="w")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger


def load_config(config_path, logger):
    """Load and validate YAML config. Raises ValueError on invalid structure."""
    if not os.path.isfile(config_path):
        raise ValueError(f"Config file not found: {config_path}")

    with open(config_path, "r") as f:
        try:
            config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in config file: {e}")

    if not isinstance(config, dict):
        raise ValueError("Invalid config structure: expected a YAML mapping")

    required_fields = ["seed", "window", "version"]
    for field in required_fields:
        if field not in config:
            raise ValueError(f"Missing required config field: {field}")

    if not isinstance(config["seed"], int):
        raise ValueError("Invalid config: 'seed' must be an integer")
    if not isinstance(config["window"], int) or config["window"] <= 0:
        raise ValueError("Invalid config: 'window' must be a positive integer")
    if not isinstance(config["version"], str):
        raise ValueError("Invalid config: 'version' must be a string")

    logger.info(
        f"Config loaded + validated (seed={config['seed']}, "
        f"window={config['window']}, version={config['version']})"
    )
    return config


def load_dataset(input_path, logger):
    """Load and validate the input CSV. Raises ValueError on any issue."""
    if not os.path.isfile(input_path):
        raise ValueError(f"Input file not found: {input_path}")

    if os.path.getsize(input_path) == 0:
        raise ValueError("Input file is empty")

    try:
        df = pd.read_csv(input_path)
    except pd.errors.EmptyDataError:
        raise ValueError("Input file is empty or has no parsable columns")
    except pd.errors.ParserError as e:
        raise ValueError(f"Invalid CSV format: {e}")

    if df.empty:
        raise ValueError("Input file contains no rows")

    if "close" not in df.columns:
        raise ValueError("Missing required column: 'close'")

    logger.info(f"Rows loaded: {len(df)}")
    return df


def compute_rolling_mean(df, window, logger):
    """Compute rolling mean on 'close' column."""
    df = df.copy()
    df["rolling_mean"] = df["close"].rolling(window=window, min_periods=window).mean()
    logger.info(f"Rolling mean computed (window={window})")
    return df


def compute_signal(df, logger):
    """Generate binary signal: 1 if close > rolling_mean else 0.
    Rows without a valid rolling_mean (first window-1 rows) are excluded
    from signal computation and dropped before metrics are calculated.
    """
    df = df.copy()
    valid = df.dropna(subset=["rolling_mean"]).copy()
    valid["signal"] = (valid["close"] > valid["rolling_mean"]).astype(int)
    logger.info(
        f"Signal generated for {len(valid)} rows "
        f"({len(df) - len(valid)} initial rows excluded due to insufficient window)"
    )
    return valid


def write_metrics(metrics, output_path):
    """Write metrics dict to JSON file. Always called (success or error)."""
    with open(output_path, "w") as f:
        json.dump(metrics, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="MLOps batch signal job")
    parser.add_argument("--input", required=True, help="Path to input CSV file")
    parser.add_argument("--config", required=True, help="Path to config YAML file")
    parser.add_argument("--output", required=True, help="Path to output metrics JSON file")
    parser.add_argument("--log-file", required=True, help="Path to log file")
    args = parser.parse_args()

    logger = setup_logging(args.log_file)
    start_time = time.time()
    logger.info("Job start")

    version = "v1"  # fallback if config fails before version is known

    try:
        config = load_config(args.config, logger)
        version = config["version"]
        np.random.seed(config["seed"])

        df = load_dataset(args.input, logger)
        df = compute_rolling_mean(df, config["window"], logger)
        signal_df = compute_signal(df, logger)

        signal_rate = float(signal_df["signal"].mean())
        rows_processed = int(len(signal_df))
        latency_ms = int((time.time() - start_time) * 1000)

        metrics = {
            "version": version,
            "rows_processed": rows_processed,
            "metric": "signal_rate",
            "value": round(signal_rate, 4),
            "latency_ms": latency_ms,
            "seed": config["seed"],
            "status": "success",
        }

        write_metrics(metrics, args.output)

        logger.info(
            f"Metrics summary: rows_processed={rows_processed}, "
            f"signal_rate={metrics['value']}, latency_ms={latency_ms}"
        )
        logger.info("Job end | status=success")
        print(json.dumps(metrics, indent=2))
        sys.exit(0)

    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        error_metrics = {
            "version": version,
            "status": "error",
            "error_message": str(e),
        }
        write_metrics(error_metrics, args.output)

        logger.exception(f"Exception occurred: {e}")
        logger.info("Job end | status=error")
        print(json.dumps(error_metrics, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()