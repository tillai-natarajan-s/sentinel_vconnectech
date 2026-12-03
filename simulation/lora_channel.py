"""LoRa airtime (Semtech AN1200.13) and pure-ALOHA delivery probability e^(-2G)."""
import csv, math, os

OUT = os.path.join(os.path.dirname(__file__), "..", "results")


def airtime_s(payload, sf=7, bw=125e3, cr=1, preamble=8, implicit=0, ldro=0):
    ts = 2 ** sf / bw
    n = 8 + max(math.ceil((8 * payload - 4 * sf + 28 + 16 - 20 * implicit) / (4 * (sf - 2 * ldro))) * (cr + 4), 0)
    return (preamble + 4.25 + n) * ts


def delivery(nodes, interval_s, ta):
    g = nodes * ta / interval_s
    return math.exp(-2 * g)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, pl in (("health digest", 24), ("query", 4), ("reply", 6)):
        print(f"{name:14s} {pl:2d} B -> {airtime_s(pl) * 1000:.1f} ms")
    ta = airtime_s(24)
    rows = []
    for n in (16, 32, 64, 100, 1000):
        rows.append(dict(nodes=n, fixed_30s_pct=round(100 * delivery(n, 30, ta), 1), adaptive_120s_pct=round(100 * delivery(n, 120, ta), 1)))
    with open(os.path.join(OUT, "lora_channel.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
