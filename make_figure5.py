import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["font.family"] = "serif"
plt.rcParams["font.serif"] = ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"]
inst = [f"P{i}" for i in range(1, 11)]
en = [400.23, 395.46, 425.23, 485.88, 776.23, 732.94, 712.53, 465.66, 470.47, 464.62]
ts = [615.2, 609.4, 657.2, 1055.2, 1194.2, 1127.6, 1096.2, 1117.4, 723.8, 1215.8]
fig, ax = plt.subplots(figsize=(9.3, 4.6))
ax.plot(inst, en, marker="D", ms=4, color="#4472C4", lw=1.6, label="EN-Exact")
ax.plot(inst, ts, marker="s", ms=4, color="#ED7D31", lw=1.6, label="TS-Exact")
ax.set_ylim(0, 1400)
ax.set_ylabel("CPU TIME (S)", fontsize=10)
ax.set_xlabel("TEST INSTANCES", fontsize=10)
ax.tick_params(axis="x", labelsize=14)
ax.grid(axis="x", color="#D9D9D9")
for sp in ("top", "right", "left"):
    ax.spines[sp].set_visible(False)
ax.spines["bottom"].set_color("#BFBFBF")
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=2, frameon=False, fontsize=13)
fig.tight_layout()
fig.savefig("CPU_1.pdf")
fig.savefig("CPU_1.png", dpi=80)
