import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# INPUT / OUTPUT FILES
# ============================================================

INPUT_FILE = "infinite_capacity_results.txt"

FIGURE_12 = "infinite_capacity_figure12_message_capacity.pdf"
FIGURE_13 = "infinite_capacity_figure13_ER_SPE.pdf"


# ============================================================
# LOAD RESULTS
# ============================================================

df = pd.read_csv(INPUT_FILE, sep="\t")

# Keep only successful experiments
df = df[df["success"] == True].copy()

# Sort by reuse factor
df = df.sort_values("reuse_factor")


# ============================================================
# COMPUTE EMBEDDING RATE
# ============================================================
# ER = secret message size in bits / number of words
#      in the selected stego-file

df["ER_bit_per_word"] = (
    df["secret_bits"] / df["n_words_cover"]
)


# ============================================================
# FIGURE 12
# THEORETICALLY INFINITE MESSAGE-LENGTH CAPACITY
# ============================================================

fig, ax = plt.subplots(figsize=(8, 5))

ax.plot(
    df["reuse_factor"],
    df["message_length_words"],
    marker="o",
    linewidth=2,
    label="Secret message length"
)

ax.plot(
    df["reuse_factor"],
    df["matrix_distinct_words"],
    linestyle="--",
    linewidth=2,
    label="Distinct words in Word Matrix"
)

# Annotate message lengths
for x, y in zip(
    df["reuse_factor"],
    df["message_length_words"]
):
    ax.annotate(
        f"{int(y)}",
        (x, y),
        textcoords="offset points",
        xytext=(0, 7),
        ha="center",
        fontsize=9
    )

ax.set_xlabel("Word reuse factor")
ax.set_ylabel("Number of words")

ax.set_xticks(df["reuse_factor"])
ax.set_xticklabels(
    [f"{int(x)}×" for x in df["reuse_factor"]]
)

ax.set_title(
    "Message-Length Capacity Beyond the Nominal Word Matrix Size"
)

ax.grid(True, linestyle="--", alpha=0.4)
ax.legend()

plt.tight_layout()
plt.savefig(FIGURE_12, bbox_inches="tight")
plt.savefig(
    FIGURE_12.replace(".pdf", ".png"),
    dpi=300,
    bbox_inches="tight"
)
plt.close()


# ============================================================
# FIGURE 13
# ER AND SPE EVOLUTION
# ============================================================

fig, ax1 = plt.subplots(figsize=(8, 5))

# ------------------------
# Left axis: ER
# ------------------------

line1 = ax1.plot(
    df["reuse_factor"],
    df["ER_bit_per_word"],
    marker="o",
    linewidth=2,
    label="Embedding Rate (ER)"
)

ax1.set_xlabel("Word reuse factor")
ax1.set_ylabel("ER (bit/word)")

ax1.set_xticks(df["reuse_factor"])
ax1.set_xticklabels(
    [f"{int(x)}×" for x in df["reuse_factor"]]
)

# ER annotations
for x, y in zip(
    df["reuse_factor"],
    df["ER_bit_per_word"]
):
    ax1.annotate(
        f"{y:.1f}",
        (x, y),
        textcoords="offset points",
        xytext=(0, 7),
        ha="center",
        fontsize=8
    )


# ------------------------
# Right axis: SPE
# ------------------------

ax2 = ax1.twinx()

line2 = ax2.plot(
    df["reuse_factor"],
    df["secure_payload_efficiency"],
    marker="s",
    linestyle="--",
    linewidth=2,
    label="Secure Payload Efficiency (SPE)"
)

ax2.set_ylabel("SPE (bit/bit)")


# SPE annotations
for x, y in zip(
    df["reuse_factor"],
    df["secure_payload_efficiency"]
):
    ax2.annotate(
        f"{y:.3f}",
        (x, y),
        textcoords="offset points",
        xytext=(0, -15),
        ha="center",
        fontsize=8
    )


# ------------------------
# Combined legend
# ------------------------

lines = line1 + line2
labels = [line.get_label() for line in lines]

ax1.legend(
    lines,
    labels,
    loc="center right"
)

ax1.grid(True, linestyle="--", alpha=0.4)

plt.title(
    "Embedding Rate and Secure Payload Efficiency "
    "with Increasing Message Length"
)

plt.tight_layout()
plt.savefig(FIGURE_13, bbox_inches="tight")
plt.savefig(
    FIGURE_13.replace(".pdf", ".png"),
    dpi=300,
    bbox_inches="tight"
)
plt.close()


# ============================================================
# DISPLAY VALUES USED IN THE ARTICLE
# ============================================================

print(
    df[
        [
            "reuse_factor",
            "matrix_distinct_words",
            "message_length_words",
            "n_words_cover",
            "ER_bit_per_word",
            "secure_payload_efficiency"
        ]
    ].to_string(index=False)
)

print("\nGenerated:")
print(FIGURE_12)
print(FIGURE_13)