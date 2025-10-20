import re

STATS_FILE = "gem5_outputs/sam-runs/fluidanimate-simlarge/insecure-4KiB-256KiB/stats.txt"

def sum_matching_values(pattern: str):
    regex = re.compile(pattern)
    total = 0
    matches = []

    with open(STATS_FILE, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            key, value = parts[0], parts[1]
            if regex.search(key):
                try:
                    val = int(value)
                    total += val
                    matches.append((key, val))
                except ValueError:
                    pass
    return total, matches

def main(patterns: list[str]):
    grand_total = 0
    for pattern in patterns:
        total, matches = sum_matching_values(pattern)
        grand_total += total

        print(f"\nRegex: {pattern}")
        print("Matched lines:")
        for k, v in matches:
            print(f"  {k} = {v}")
        print(f"Subtotal for {pattern}: {total}")

    print(f"\n=== Grand Total (all regexes) ===\n{grand_total}")

if __name__ == "__main__":
    main([
        r".*.numCycles$",
    ])
