import subprocess
import argparse
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import time


def run_xml_then_mcpat(benchmark, flag, template, gen_script, run_script, gem5_output_root, num_retries=0):
    """Run XML generation, then McPAT (only if XML succeeds), for one flag."""
    try:
        print(f"\n[XML] Starting Gem5→McPAT parse for '{flag}'")
        gen_cmd = [
            "python3", gen_script,
            "--benchmark", benchmark,
            "--flag", flag,
            "--template", template,
            "--gem5_output_root", gem5_output_root
        ]
        xml_result = subprocess.run(gen_cmd, capture_output=True, text=True)
        xml_output = f"\n=== [{flag}] Gem5toMcPAT Result ==={xml_result.stdout}"
        print(xml_output)

        if xml_result.returncode != 0:
            print(f"[✗] XML generation failed for '{flag}' (exit code {xml_result.returncode}).")
            if num_retries < 5:
                print(f"Retrying XML generation for '{flag}' (attempt {num_retries + 1}/5)...")
                run_xml_then_mcpat(benchmark, flag, template, gen_script, run_script, gem5_output_root, num_retries + 1)
            else:
                print(f"[✗] Max retries reached for XML generation for '{flag}'. Aborting.")
            return flag, False

        print(f"[✓] XML generation complete for '{flag}'. Starting McPAT...")

        # Small delay to ensure filesystem stability
        time.sleep(5)
        run_cmd = ["python3", run_script, "--flag", flag]
        mcpat_result = subprocess.run(run_cmd, capture_output=True, text=True)
        mcpat_output = f"\n=== [{flag}] McPAT Result ==="
        if mcpat_result.stderr:
            mcpat_output += f"\n[{flag}] Errors:\n{mcpat_result.stderr}"
        print(mcpat_output)

        if mcpat_result.returncode == 0:
            print(f"[✓] McPAT run complete for '{flag}'.")
            return flag, True
        else:
            print(f"[✗] McPAT run failed for '{flag}' (exit code {mcpat_result.returncode}).")
            return flag, False

    except Exception as e:
        print(f"[✗] Exception during processing for '{flag}': {e}")
        return flag, False


def main():
    parser = argparse.ArgumentParser(description="Run Gem5→McPAT XML + McPAT per flag, in parallel.")
    parser.add_argument("--benchmark", default="all")
    parser.add_argument("--flag", default="all")
    parser.add_argument("--template", default="one_l3_w_metadata_cache")
    parser.add_argument("--gen_script", default="Gem5McPatParser.py")
    parser.add_argument("--run_script", default="run_all_mcpat_infiles.py")
    parser.add_argument("--gem5_output_root", default="gem5_outputs/sam-runs/{benchmark}-simlarge/{flag}-64KiB-256KiB", help="Root directory for gem5 outputs.")
    parser.add_argument("--clear", default=True, action="store_true")
    args = parser.parse_args()

    gen_script = os.path.abspath(args.gen_script)
    run_script = os.path.abspath(args.run_script)

    if args.clear:
        print("Clearing old mcpat folders...")
        subprocess.run(["rm", "-rf", "mcpat_infiles"])
        subprocess.run(["rm", "-rf", "mcpat_results"])

    flags = ["always", "never", "insecure"] if args.flag == "all" else [args.flag]
    print(f"\nLaunching {len(flags)} parallel XML→McPAT chains...\n")

    with ThreadPoolExecutor(max_workers=len(flags)) as executor:
        futures = {
            executor.submit(run_xml_then_mcpat, args.benchmark, flag, args.template, gen_script, run_script, args.gem5_output_root): flag
            for flag in flags
        }

        for future in as_completed(futures):
            flag, success = future.result()
            print(f"--- [{flag}] chain {'✓ completed successfully' if success else '✗ failed'} ---\n")

    print("\nAll XML + McPAT runs complete.\n")


if __name__ == "__main__":
    main()
