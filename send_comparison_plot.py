#!/usr/bin/env python3

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator, MultipleLocator


SCRIPT_DIR = Path(__file__).resolve().parent
EVALUATION_DIR = SCRIPT_DIR / "Evaluation"

# VANILLA_CSV = (
#     EVALUATION_DIR / "10users-vanilla-send-5m-0p25ups"
#     / "10users-vanilla-send-5m-0p25ups_stats_history.csv"
# )
# SERVERLESS_CSV = (
#     EVALUATION_DIR / "10users-serverless-send-5m-0p25ups"
#     / "10users-serverless-send-5m-0p25ups_stats_history.csv"
# )

VANILLA_CSV = (
    EVALUATION_DIR / "2_vanilla-send-1proc"
    / "2_vanilla-send-1proc_stats_history.csv"
)
SERVERLESS_CSV = (
    EVALUATION_DIR / "2_serverless-send-1proc"
    / "2_serverless-send-1proc_stats_history.csv"
)

VANILLA_COLOR = "#2563EB"
SERVERLESS_COLOR = "#DC2626"
USER_COUNT_COLOR = "#4B5563"


def read_stats_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)

    # Locust can write an endpoint-specific row and an aggregate row for
    # the same timestamp. Keep only the aggregate for the whole workload.
    df = df.loc[df["Name"] == "Aggregated"].copy()
    df = df.sort_values("Timestamp").reset_index(drop=True)
    if df.empty:
        raise ValueError(f"No aggregated statistics found in {path}")

    df["Elapsed"] = df["Timestamp"] - df["Timestamp"].iloc[0]
    # Locust's N/A entries are read as NaN by pandas; retain them so that
    # missing latency measurements are not plotted as zero latency.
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


def style_axis(ax, y_label: str):
    ax.set_facecolor("#f7f8fa")
    ax.grid(which="major", color="#9CA3AF", alpha=0.28, linewidth=0.75)
    ax.set_axisbelow(True)

    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color("#6B7280")
        ax.spines[spine].set_linewidth(1.0)
    ax.tick_params(axis="y", length=0)

    # Horizontal, left-aligned metric labels, as in performance_plot2.py.
    ax.text(
        0.0, 1.035, y_label,
        transform=ax.transAxes,
        ha="left", va="bottom", fontsize=13,
    )
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))


def main():
    parser = argparse.ArgumentParser(
        description="Compare server-based and serverless send benchmarks."
    )
    parser.add_argument("--vanilla", type=Path, default=VANILLA_CSV)
    parser.add_argument("--serverless", type=Path, default=SERVERLESS_CSV)
    parser.add_argument("--output", type=Path,
                        default=SCRIPT_DIR / "send_comparison_2.png",
                        help="Output PNG path")
    parser.add_argument("--save-pdf", action="store_true",
                        help="Also save a vector PDF for the paper")
    args = parser.parse_args()

    vanilla = read_stats_csv(args.vanilla)
    serverless = read_stats_csv(args.serverless)
    setup_style()

    # Full-width figure for a two-column paper. The user-count panel can
    # be shorter because it contains only the common workload profile.
    fig, (ax_rps, ax_p95, ax_users) = plt.subplots(
        3, 1, sharex=True, figsize=(7.0, 5.5),
        gridspec_kw={"height_ratios": [1, 1, 0.7]},
    )
    fig.patch.set_facecolor("white")

    series = [
        (vanilla, "Server-based send", VANILLA_COLOR, 1.7, 3),
        (serverless, "Serverless send", SERVERLESS_COLOR, 1.7, 5),
    ]

    # First and second panels: throughput and p95 response time.
    # Lines without per-sample markers avoid clutter at one sample/second.
    for ax, column, label in [
        (ax_rps, "Requests/s", "Throughput [Requests/s]"),
        (ax_p95, "95%", "p95 latency [ms]"),
    ]:
        for df, name, color, linewidth, zorder in series:
            ax.plot(df["Elapsed"], df[column], label=name,
                    color=color, linewidth=linewidth, zorder=zorder)
        style_axis(ax, label)

    ax_p95.set_ylim(0, 100)
    ax_p95.set_yticks([0, 20, 40, 60, 80, 100])

    ax_rps.set_ylim(0, 3000)
    ax_rps.set_yticks([0, 1000, 2000, 3000])

    # Third panel: both runs have the same user ramp-up profile.
    # A step line reflects the discrete changes in user count.
    ax_users.step(vanilla["Elapsed"], vanilla["User Count"], where="post",
                  color=USER_COUNT_COLOR, linewidth=1.7)
    style_axis(ax_users, "User count")
    ax_users.set_yticks([0, 10, 20, 30, 40])
    ax_users.set_ylim(0, max(10, vanilla["User Count"].max()) * 1.12)

    # Shared elapsed-time axis: do not interpolate or truncate either run.
    end_time = max(vanilla["Elapsed"].max(), serverless["Elapsed"].max())
    ax_users.set_xlim(0, 400)
    # ax_users.xaxis.set_major_locator(MultipleLocator(60))
    ax_users.set_xlabel("Elapsed time [s]")

    # A single legend serves both comparison panels.
    handles, labels = ax_rps.get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="lower center",
        bbox_to_anchor=(0.5, 0.01), ncol=2, frameon=False,
        fontsize=13, columnspacing=1.2, handlelength=2.2,
    )
    fig.tight_layout(rect=(0.0, 0.09, 1.0, 1.0), h_pad=1.35)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=600, facecolor="white")
    print(f"Saved PNG to: {args.output}")

    if args.save_pdf:
        pdf_path = args.output.with_suffix(".pdf")
        fig.savefig(pdf_path, facecolor="white")
        print(f"Saved PDF to: {pdf_path}")

    plt.close(fig)


if __name__ == "__main__":
    main()
