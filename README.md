# Gem5 to McPAT Automation Pipeline

This repository automates the process of generating McPAT-compatible XML files from Gem5 simulation outputs and then running McPAT to extract power, performance, and area metrics.

## Overview

This pipeline consists of **three major stages**:

1. **Gem5 Parsing → McPAT XML Generation**  
   - Extracts stats and configuration data from Gem5 output directories  
   - Maps Gem5 stats into a McPAT-compatible XML template  
   - Produces per-benchmark XML files in `mcpat_infiles/<flag>/`

2. **McPAT Power Simulation**  
   - Runs McPAT on each generated XML  
   - Appends simulation metadata (currently only total cycles) to each output file  

3. **Parallelized Orchestration**  
   - Runs the entire Gem5→McPAT chain for multiple flags (`always`, `never`, `insecure`) in parallel  

## File Structure
Assumes that 

## How-To Quick Start

```
python3 parse_and_run_mcpat.py --gem5_output_root example_gem5_outputs/{benchmark}-simlarge/{flag}-64KiB-256KiB
```
