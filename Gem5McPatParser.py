import re
import json
import os
import shutil
import argparse

# -----------------------------
# Regex patterns
# -----------------------------
COMP_RE = re.compile(r'<component\s+id="([^"]+)"\s+name="([^"]+)">')
PARAM_RE = re.compile(r'<param\s+name="([^"]+)"\s+value="([^"]+)"\s*/>')
STAT_RE  = re.compile(r'<stat\s+name="([^"]+)"\s+value="([^"]+)"\s*/>')

STATS_FILE = []

# -----------------------------
# Regex sum helper (standalone)
# -----------------------------
def regex_sum(patterns):
    """
    Sum values in stats.txt matching any of the given regex patterns.
    """
    if isinstance(patterns, str):
        patterns = [patterns]

    regexes = [re.compile(p) for p in patterns]
    total = 0
    with open(STATS_FILE, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            key, value = parts[0], parts[1]
            for regex in regexes:
                if regex.search(key):
                    try:
                        total += int(value)
                    except ValueError:
                        try:
                            total += float(value)
                        except ValueError:
                            pass
    return total

# -----------------------------
# Regex max helper (standalone)
# -----------------------------
def regex_max(patterns):
    """
    Find the maximum value in stats.txt matching any of the given regex patterns.
    Returns 0 if no matches are found.
    """
    if isinstance(patterns, str):
        patterns = [patterns]

    regexes = [re.compile(p) for p in patterns]
    max_val = float("-inf")

    with open(STATS_FILE, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            key, value = parts[0], parts[1]
            for regex in regexes:
                if regex.search(key):
                    try:
                        val = float(value)
                        max_val = max(max_val, val)
                    except ValueError:
                        pass

    return max_val if max_val != float("-inf") else 0

# -----------------------------
# Dict <-> JSON helpers
# -----------------------------
def dicts_to_json(dict_map, file_path: str):
    serializable = {}
    for key, d in dict_map.items():
        d_copy = {k: list(v) if isinstance(v, tuple) else v for k, v in d.items()}
        serializable[key] = d_copy
    with open(file_path, "w") as f:
        json.dump(serializable, f, indent=2)

def json_to_dicts(file_path: str):
    with open(file_path, "r") as f:
        data = json.load(f)
    dict_map = {}
    for key, d in data.items():
        d_copy = {k: tuple(v) if isinstance(v, list) else v for k, v in d.items()}
        dict_map[key] = d_copy
    return dict_map

# -----------------------------
# Parse McPAT XML into dict
# -----------------------------
def parse_mcpat_file(file_path: str):
    results = {}
    current_component = None

    with open(file_path, "r") as f:
        for line in f:
            line = line.strip()

            # Component
            m = COMP_RE.match(line)
            if m:
                cid, name = m.groups()
                current_component = cid
                results[cid] = {
                    "label": (cid, name),
                    "val": (None, cid),
                    "isa": "component"
                }
                continue

            # Param
            m = PARAM_RE.match(line)
            if m:
                pname, value = m.groups()
                full_id = f"{current_component}.{pname}" if current_component else pname
                results[full_id] = {
                    "label": (pname, current_component),
                    "val": (value, pname),
                    "isa": "param"
                }
                continue

            # Stat
            m = STAT_RE.match(line)
            if m:
                sname, value = m.groups()
                full_id = f"{current_component}.{sname}" if current_component else sname
                results[full_id] = {
                    "label": (sname, current_component),
                    "val": (value, sname),
                    "isa": "stat"
                }
                continue

    return results

# -----------------------------
# Parse gem5 config + stats
# -----------------------------
def parse_gem5_results(config_path: str, stats_path: str):
    results = {}
    with open(config_path, "r") as f:
        config = json.load(f)

    # Example: clock
    clk_ps = config.get("board", {}).get("clk_domain", {}).get("clock", None)
    if clk_ps:
        freq_mhz = int(round(1e6 / clk_ps[0]))
        results["clock_rate"] = {
            "label": ("clock_rate", None),
            "val": (freq_mhz, "clock_rate"),
            "isa": "param"
        }

    # Cache line size
    cache_line_size = config.get("board", {}).get("cache_line_size", None)
    if cache_line_size:
        results["cache_line_size"] = {
            "label": ("cache_line_size", None),
            "val": (cache_line_size, "cache_line_size"),
            "isa": "param"
        }

    # Stats
    with open(stats_path, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 2:
                continue
            stat_id, val = parts[0], parts[1]
            try:
                val = int(val)
            except ValueError:
                try:
                    val = float(val)
                except ValueError:
                    continue
            results[stat_id] = {
                "label": (stat_id, None),
                "val": (val, stat_id),
                "isa": "stat"
            }
    return results

# -----------------------------
# Safe eval with regex_sum
# -----------------------------
def safe_eval(expr, context):
    """
    Evaluate an expression that may contain:
    - regex_sum([...]) calls
    - references to stat keys (present in context dict)
    - plain literals or arithmetic
    """
    # Replace stat IDs with their numeric values if available
    for key in sorted(context.keys(), key=len, reverse=True):
        if key in expr:
            val = context[key]["val"][0]
            expr = expr.replace(key, str(val))

    local_ctx = {
        "regex_sum": regex_sum,
        "regex_max": regex_max,
    }
    return eval(expr, {"__builtins__": {}}, local_ctx)


# -----------------------------
# Apply mapping
# -----------------------------
def apply_mapping(dict_map, mapping_file, dict2=None):
    mappings = {}
    with open(mapping_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" in line:
                old_id, new_expr = line.split(":", 1)
                mappings[old_id.strip()] = new_expr.strip()

    updated = {}
    for key, entry in dict_map.items():
        if key in mappings:
            expr = mappings[key]

            # Handle comma-separated values
            if "," in expr and not expr.startswith("regex_sum"):
                parts = [safe_eval(p.strip(), dict2 or {}) for p in expr.split(",")]
                new_val = ",".join(str(p) for p in parts)
                entry["val"] = (new_val, key)

            else:
                # Formula, regex_sum, or literal
                try:
                    new_val = safe_eval(expr, dict2 or {})
                except ZeroDivisionError:
                    new_val = 0
                except Exception:
                    new_val = dict2[expr]['val'][0]  # fallback to literal string
                entry["val"] = (new_val, key)

        updated[key] = entry
    return updated

# -----------------------------
# Patch original XML file
# -----------------------------
def patch_mcpat_file(xml_in, xml_out, dict_map):
    with open(xml_in, "r") as fin, open(xml_out, "w") as fout:
        current_component = None
        for line in fin:
            # Track component scope
            m = COMP_RE.match(line.strip())
            if m:
                cid, _ = m.groups()
                current_component = cid

            if "<param" in line or "<stat" in line:
                m = re.search(r'name="([^"]+)"\s+value="([^"]+)"', line)
                if m:
                    name = m.group(1)
                    full_id = f"{current_component}.{name}" if current_component else name
                    if full_id in dict_map:
                        new_val = dict_map[full_id]["val"][0]
                        line = re.sub(r'value="[^"]+"', f'value="{new_val}"', line)
            fout.write(line)

def perform_parse(
        benchmark, 
        template, 
        dest_dir="mcpat_infiles", 
        flag="always",
        benchmark_root="gem5_outputs/sam-runs/{benchmark}-simlarge/{flag}-64KiB-256KiB"
    ):
    global STATS_FILE
    benchmark_root = benchmark_root.format(benchmark=benchmark, flag=flag)
    mapping = f"{template}_mapping"

    parsed = parse_mcpat_file(f"templates/{template}.xml")
    STATS_FILE = f"{benchmark_root}/stats.txt"
    gem5results = parse_gem5_results(
        f"{benchmark_root}/config.json",
        STATS_FILE
    )
    parsed = apply_mapping(parsed, f"mappings/{mapping}.txt", gem5results)

    output_xml = f"{benchmark}.xml"
    patch_mcpat_file(f"templates/{template}.xml", output_xml, parsed)

    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, output_xml)

    shutil.move(output_xml, dest_path)

# -----------------------------
# Main
# -----------------------------
if __name__ == "__main__":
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


    parser = argparse.ArgumentParser(description="Generate McPAT XMLs from gem5 outputs.")
    parser.add_argument("--benchmark", required=True, help="Benchmark name or 'all' to process all benchmarks.")
    parser.add_argument("--gem5_output_root", default="gem5_outputs/sam-runs/{benchmark}-simlarge/{flag}-64KiB-256KiB", help="Root directory for gem5 outputs.")
    parser.add_argument("--flag", required=True, help="Flag (e.g., always, never, insecure).")
    parser.add_argument("--template", required=False, help="Template XML name (without .xml).")
    args = parser.parse_args()

    benchmark = args.benchmark
    run_all_benchmarks = args.benchmark == "all"
    flag = args.flag  # "always", "insecure", "never"
    if not args.template:
        template = "one_l3_w_metadata_cache"
    else:
        template = args.template

    if run_all_benchmarks:
        for benchmark in benchmarks:
            perform_parse(benchmark, template, dest_dir=f"mcpat_infiles/{flag}", flag=flag, benchmark_root=args.gem5_output_root)
    else:
        perform_parse(benchmark, template, dest_dir=f"mcpat_infiles/{flag}", flag=flag, benchmark_root=args.gem5_output_root)