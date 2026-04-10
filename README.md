# Ollama Benchmark

CLI tool to benchmark [Ollama](https://ollama.com) model inference performance across configurable context sizes.

## Features

- Lists all models with family, parameter size, quantization, and file size
- Flexible selection of models and context sizes (indices, ranges, wildcards, or custom values)
- Streaming generation with real-time progress indicator
- Measures TTFT (Time to First Token), prompt eval speed, and generation speed
- VRAM usage tracking per context size via `/api/ps`
- VRAM estimation via linear regression before each test
- Automatic model unloading between tests to ensure clean VRAM state
- Binary search for max working context when a size fails
- Per-model max context detection via `/api/show`
- Multi-model comparison tables with colored output (green=best, red=worst)
- Total benchmark elapsed time

## Usage

```bash
pip install -r requirements.txt
python benchmark_ollama.py
```

The tool will prompt you for:

1. **Server host** - defaults to `http://localhost:11434`
2. **Models** - select by number, range (`1-3`), comma-separated (`1,3,5`), or `*` for all
3. **Context sizes** - same selection syntax, or type custom values directly (e.g. `4096,150000`)

## Example Output

```
=======================================================
  OLLAMA BENCHMARK - Performance Test
=======================================================

Available models on server:
   1) gemma4:26b       gemma4        26B Q4_K_M   16.2 GB

Context    | VRAM       | TTFT (s)  | Prompt tk  | Prompt t/s  | Gen tk   | Gen t/s   | Gen time
--------------------------------------------------------------------------------------------------
4096       | 18.5 GB    | 0.892     | 35         | 152.30      | 1340     | 32.10     | 41.74
8192       | 19.2 GB    | 0.915     | 35         | 150.88      | 1325     | 31.85     | 41.60
131072     | 40.0 GB    | 273.068   | 35         | 149.45      | 1335     | 31.31     | 42.63
```

## Requirements

- Python 3.6+
- A running Ollama server
