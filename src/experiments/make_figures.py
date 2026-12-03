"""Regenerate benchmark and Pareto figures from saved CSV data."""

import argparse
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt


def benchmark_figures(csv_path):
    df = pd.read_csv(csv_path)
    # Compare identical query sets; Bellman-Ford is a separate subset.
    output = Path(csv_path).parent
    stem = Path(csv_path).stem
    for metric, label in [("seconds", "Time (s)"), ("expanded", "Expanded nodes")]:
        subset = df[df.algorithm != "bellman_ford"]
        groups = (
            subset.groupby(["algorithm", "query"])[metric].median().unstack(0).dropna()
        )
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.boxplot(
            [groups[c] for c in groups],
            tick_labels=list(groups.columns),
            showfliers=False,
        )
        ax.set_ylabel(label)
        ax.tick_params(axis="x", rotation=20)
        fig.tight_layout()
        fig.savefig(output / f"{stem}_{metric}.png", dpi=180)
        plt.close(fig)
    if "bellman_ford" in set(df.algorithm):
        paired = df.groupby(["algorithm", "query"]).seconds.median().unstack(0).dropna()
        paired.describe().to_csv(output / f"{stem}_paired_bellman_ford.csv")


def pareto_figure(csv_path):
    df = pd.read_csv(csv_path).sort_values("distance")
    fig, ax = plt.subplots()
    ax.plot(df.distance / 1000, df.effort, "o-")
    ax.set(xlabel="Distance (km)", ylabel="Modelled effort cost")
    fig.tight_layout()
    fig.savefig(Path(csv_path).with_suffix(".png"), dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--pareto", action="store_true")
    a = p.parse_args()
    (pareto_figure if a.pareto else benchmark_figures)(a.csv)
