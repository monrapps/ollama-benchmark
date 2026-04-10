# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Single-file Python CLI tool (`benchmark_ollama.py`) that benchmarks Ollama model inference performance across configurable context sizes.

## Running

```bash
pip install -r requirements.txt
python benchmark_ollama.py
```

Interactive prompts: server host, model selection, context size selection (predefined list or custom values). No CLI arguments.

## Architecture

All logic in `benchmark_ollama.py`. Key flow: `main()` → `list_models()` → `select_models()` → `select_contexts()` → `run_benchmark()` per model → `show_comparison()` if multiple models.

Key components:
- `run_single_test()`: streaming generation, measures TTFT, prompt eval speed, gen speed, VRAM usage
- `run_benchmark()`: iterates contexts ascending, binary search on failure to find max working context
- `unload_model()`: sends `keep_alive: 0` to free VRAM before each test
- `estimate_vram()`: linear regression from last 2 data points to predict VRAM for next context
- `parse_selection()` / `parse_custom_contexts()`: flexible input (indices, ranges, wildcards, raw values)

## Ollama API Endpoints Used

- `GET /api/tags` — list available models (name, family, param_size, quant, file size)
- `POST /api/show` — get model metadata (max context length from `model_info`)
- `POST /api/generate` — run inference (streaming mode), also used for unload (`keep_alive: 0`)
- `GET /api/ps` — get loaded model memory usage (`size`, `size_vram`)

## Workflow

All changes MUST be submitted via Pull Request. Do not commit directly to master.
