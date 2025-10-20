import os
import re
import subprocess
import argparse

# List of benchmarks
benchmarks = [
    "blackscholes",
    "bodytrack",
    "canneal",
    "facesim",
    "fluidanimate",
    "freqmine",
    "raytrace",
    "streamcluster",
    "swaptions"
]

MCPAT_DIR = "../mcpat"

# Regex to match: <stat name="total_cycles" value="781861680"/>
cycle_pattern = re.compile(r'<stat\s+name="total_cycles"\s+value="([\d.eE+-]+)"')

def get_total_cycles(xml_path):
    """Extract total_cycles value from the XML file."""
    try:
        with open(xml_path, "r") as f:
            text = f.read()
        match = cycle_pattern.search(text)
        return match.group(1) if match else "N/A"
    except FileNotFoundError:
        return "N/A"

def run_mcpat_all(debug=False):
    os.makedirs(OUT_DIR, exist_ok=True)

    cwd = os.getcwd()
    os.chdir(MCPAT_DIR)

    for bench in benchmarks:
        infile = os.path.join(INF_DIR, f"{bench}.xml")
        outfile = os.path.join(OUT_DIR, f"{bench}_power.txt")

        cmd = f"./mcpat -infile {infile} > {outfile}"
        if debug:
            print(f"[Running] {cmd}")

        result = subprocess.run(cmd, shell=True)

        # --- Append total_cycles info at the end of the output file ---
        total_cycles = get_total_cycles(infile)
        with open(outfile, "a") as out:
            out.write(f"\n\nNum_cycles: {total_cycles}\n")

        if debug:
            if result.returncode == 0:
                print(f"[✓] {bench} complete → {outfile} (Num_cycles: {total_cycles})")
            else:
                print(f"[✗] {bench} failed (exit code {result.returncode})")

    os.chdir(cwd)

if __name__ == "__main__":
    global INF_DIR, OUT_DIR
    parser = argparse.ArgumentParser(description="Generate McPAT XMLs from gem5 outputs.")
    parser.add_argument("--flag", required=True, help="Flag (e.g., always, never, insecure).")
    parser.add_argument("--debug", default=False, help="Enable debug output.")
    args = parser.parse_args()
    INF_DIR = f"../Gem5McPatParser/mcpat_infiles/{args.flag}"
    OUT_DIR = f"../Gem5McPatParser/mcpat_results/{args.flag}"

    run_mcpat_all(args.debug)
