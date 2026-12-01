#!/usr/bin/env python3

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator, MultipleLocator


SCRIPT_DIR = Path(__file__).resolve().parent
RUN_DIR = SCRIPT_DIR / "Evaluation" / "50users-serverless-scale-redis-5m-1ups"
STATS_CSV = RUN_DIR / "50users-serverless-scale-redis-5m-1ups_stats_history.csv"
PODS_CSV = RUN_DIR / "pod_counts.csv"

SERVERLESS_COLOR = "#DC2626"
USER_COUNT_COLOR = "#4B5563"
POD_COUNT_COLOR = "#0EA5E9"
LINEWIDTH = 1.7
POD_COLUMN = "hy-service-loc1v1_running"


def read_stats_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    # Use the aggregate row rather than duplicate endpoint-specific rows.
    df = df.loc[df["Name"] == "Aggregated"].copy()
    df = df.sort_values("Timestamp").reset_index(drop=True)
    if df.empty:
        raise ValueError(f"No aggregated statistics found in {path}")
    df["Elapsed"] = df["Timestamp"] - df["Timestamp"].iloc[0]
    # Missing latency measurements remain NaN (not zero).
    return df


def read_pod_counts(path: Path, start: float, end: float) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df.sort_values("timestamp")
    # Crop in absolute Unix time BEFORE normalizing to the benchmark start.
    df = df.loc[df["timestamp"].between(start, end)].copy()
    if df.empty:
        raise ValueError(f"No pod measurements within the benchmark interval: {path}")
    df["Elapsed"] = df["timestamp"] - start
    return df


def setup_style():
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Calibri", "Gill Sans MT"],
        "axes.labelsize": 13,
        "xtick.labelsize": 11,
        "ytick.labelsize": 11,
        "legend.fontsize": 13,
        "pdf.fonttype": 42,
    })


def style_axis(ax, y_label: str, label_color: str = "black"):
    ax.set_facecolor("#f7f8fa")
    ax.grid(which="major", color="#9CA3AF", alpha=0.28, linewidth=0.75)
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color("#6B7280")
        ax.spines[spine].set_linewidth(1.0)
    ax.tick_params(axis="y", length=0)
    ax.text(0.0, 1.035, y_label, transform=ax.transAxes,
            ha="left", va="bottom", fontsize=13, color=label_color)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))


def set_latency_scale(ax, values: pd.Series):
    # Choose sparse, rounded ticks with a top tick strictly above the peak.
    # Unlike fixed 10 ms spacing, this also works for cold-start spikes.
    peak = values.max()
    if pd.isna(peak) or peak <= 0:
        peak = 1
    locator = MaxNLocator(nbins=4, steps=[1, 2, 5, 10], integer=True)
    ticks = locator.tick_values(0, float(peak))
    if ticks[-1] <= peak:
        ticks = locator.tick_values(0, float(peak) * 1.001)
    ax.set_ylim(0, ticks[-1])
    ax.set_yticks(ticks[ticks >= 0])


def main():
    parser = argparse.ArgumentParser(description="Plot serverless scan scaling benchmarks.")
    parser.add_argument("--stats", type=Path, default=STATS_CSV)
    parser.add_argument("--pods", type=Path, default=PODS_CSV)
    parser.add_argument("--pod-column", default=POD_COLUMN,
                        help="CSV column containing the running pod count")
    parser.add_argument("--output", type=Path,
                        default=SCRIPT_DIR / "serverless_scaling.png")
    parser.add_argument("--save-pdf", action="store_true",
                        help="Also save a vector PDF for the paper")
    args = parser.parse_args()

    stats = read_stats_csv(args.stats)
    start, end = stats["Timestamp"].iloc[[0, -1]]
    pods = read_pod_counts(args.pods, start, end)
    setup_style()

    fig, (ax_rps, ax_p95, ax_users) = plt.subplots(
        3, 1, sharex=True, figsize=(7.0, 5.5),
        gridspec_kw={"height_ratios": [1, 1, 0.7]},
    )
    fig.patch.set_facecolor("white")

    for ax, column, label in [
        (ax_rps, "Requests/s", "Throughput [Requests/s]"),
        (ax_p95, "95%", "p95 latency [ms]"),
    ]:
        ax.plot(stats["Elapsed"], stats[column], label="Serverless scan",
                color=SERVERLESS_COLOR, linewidth=LINEWIDTH, zorder=5)
        style_axis(ax, label)

    # Retain the previous throughput scale, extending it if needed.
    peak_rps = stats["Requests/s"].max()
    upper_rps = max(3000, (int(peak_rps // 1000) + 1) * 1000)
    ax_rps.set_ylim(0, upper_rps)
    ax_rps.yaxis.set_major_locator(MultipleLocator(1000))
    set_latency_scale(ax_p95, stats["95%"])

    # Discrete counts are drawn as step functions, with separate y-axes.
    user_line, = ax_users.step(
        stats["Elapsed"], stats["User Count"], where="post",
        color=USER_COUNT_COLOR, linewidth=LINEWIDTH, label="User count", zorder=3,
    )
    style_axis(ax_users, "User count", "black")
    ax_users.tick_params(axis="y", labelcolor="black")
    user_max = max(1, int(stats["User Count"].max()))
    ax_users.set_ylim(0, user_max * 1.12)
    # Include the target user count as a labeled tick (0, 25, 50 here).
    user_ticks = sorted({0, user_max // 2, user_max})
    ax_users.set_yticks(user_ticks)

    ax_pods = ax_users.twinx()
    pod_line, = ax_pods.step(
        pods["Elapsed"], pods[args.pod_column], where="post",
        color=POD_COUNT_COLOR, linewidth=LINEWIDTH, label="Running pods",
    )
    ax_pods.patch.set_visible(False)
    ax_pods.grid(False)  # Avoid a second, conflicting grid.
    for spine in ["top", "left", "bottom"]:
        ax_pods.spines[spine].set_visible(False)
    ax_pods.spines["right"].set_color("#6B7280")
    ax_pods.spines["right"].set_linewidth(1.0)
    ax_pods.tick_params(axis="y", length=0, labelcolor="black")
    ax_pods.text(1.0, 1.035, "Running pods", transform=ax_pods.transAxes,
                 ha="right", va="bottom", fontsize=13, color="black")
    pod_max = max(1, int(pods[args.pod_column].max()))
    ax_pods.set_ylim(0, pod_max + max(1, pod_max * 0.2))
    ax_pods.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))

    ax_users.set_xlim(0, end - start)
    ax_users.xaxis.set_major_locator(MultipleLocator(60))
    ax_users.set_xlabel("Elapsed time [s]")

    fig.legend(
        [ax_rps.lines[0], user_line, pod_line],
        ["Serverless scan", "User count", "Running pods"],
        loc="lower center", bbox_to_anchor=(0.5, 0.01), ncol=3,
        frameon=False, fontsize=13, columnspacing=1.2, handlelength=2.2,
    )
    fig.tight_layout(rect=(0.0, 0.09, 1.0, 1.0), h_pad=1.35)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=600, facecolor="white")
    print(f"Benchmark interval: {start}–{end} ({end - start:g} s)")
    print(f"Pod measurements retained: {len(pods)}")
    print(f"Saved PNG to: {args.output}")
    if args.save_pdf:
        pdf_path = args.output.with_suffix(".pdf")
        fig.savefig(pdf_path, facecolor="white")
        print(f"Saved PDF to: {pdf_path}")
    plt.close(fig)


if __name__ == "__main__":
    main()
