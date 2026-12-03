"""Run every SENTINEL simulation and regenerate results/ (CSV + figures)."""
import drift_montecarlo, precursor_holt, lora_channel, make_figures

if __name__ == "__main__":
    print("== Drift Monte-Carlo =="); drift_montecarlo.main()
    print("\n== Holt precursor =="); precursor_holt.main()
    print("\n== LoRa channel =="); lora_channel.main()
    print("\n== Figures =="); import os; os.makedirs(make_figures.OUT, exist_ok=True)
    make_figures.fig_drift(); make_figures.fig_precursor(); make_figures.fig_lora(); print("done")
