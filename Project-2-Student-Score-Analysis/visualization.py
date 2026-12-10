"""
Bar chart of student scores, created with Matplotlib.
"""

import os

import matplotlib

# "Agg" is a non-interactive backend: it draws straight to an image file,
# so no screen or window is needed (works on servers and in tests).
# It must be selected before importing pyplot.
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

BAR_COLOR = "#4C72B0"
AVERAGE_LINE_COLOR = "#DD8452"


def create_score_chart(students, average, output_path):
    """
    Draw a bar chart of student scores and save it as a PNG file.

    Args:
        students: List of valid {"name", "score"} dictionaries.
        average: Average score, drawn as a dashed horizontal line.
        output_path: Where to save the image, e.g. "output/student_scores.png".

    Returns:
        The path of the saved image.

    Raises:
        ValueError: If there are no students to plot.
    """
    if not students:
        raise ValueError("No student data to plot.")

    names = [student["name"] for student in students]
    scores = [student["score"] for student in students]

    folder = os.path.dirname(output_path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 6))
    try:
        bars = ax.bar(names, scores, color=BAR_COLOR)

        # Write each score just above its bar.
        ax.bar_label(bars, padding=3)

        ax.axhline(average, color=AVERAGE_LINE_COLOR, linestyle="--",
                   linewidth=1.5, label=f"Average: {average:.2f}")

        ax.set_title("Student Test Scores (Simulated Sample Data)",
                     fontsize=14, fontweight="bold")
        ax.set_xlabel("Student")
        ax.set_ylabel("Score (marks)")
        # Scores are out of 100; extra headroom leaves space for labels.
        ax.set_ylim(0, 110)
        ax.grid(axis="y", alpha=0.3)
        ax.set_axisbelow(True)  # draw grid lines behind the bars
        ax.legend(loc="upper left")

        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
    finally:
        # Free the memory used by the figure, even if saving failed.
        plt.close(fig)

    return output_path
