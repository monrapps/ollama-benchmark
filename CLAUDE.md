# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Single-file Python CLI tool (`benchmark_ollama.py`) that benchmarks Ollama model inference performance across configurable context sizes. Communicates with the Ollama REST API (`/api/tags` for model listing, `/api/generate` for inference).

## Running

```bash
pip install -r requirements.txt
python benchmark_ollama.py
```

Interactive prompts: server host, model selection, context size selection (predefined or custom values). No CLI arguments.

## Architecture

All logic in `benchmark_ollama.py`. Key flow: `main()` → `list_models()` → `select_models()` → `select_contexts()` → `run_benchmark()` per model → `show_comparison()` if multiple models.

Key components:
- `run_single_test()`: runs one benchmark (streaming, measures TTFT, prompt eval, gen speed, VRAM via `/api/ps`)
- `run_benchmark()`: iterates contexts in ascending order, triggers binary search on failure to find max working context
- `unload_model()`: sends `keep_alive: 0` to free VRAM before each test
- `estimate_vram()`: linear regression from last 2 data points to predict VRAM for next context
- `parse_selection()` / `parse_custom_contexts()`: flexible input parsing (indices, ranges, wildcards, or raw values)

## Workflow

All changes MUST be submitted via Pull Request. Do not commit directly to master.
