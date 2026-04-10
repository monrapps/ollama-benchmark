#!/usr/bin/env python3

import requests
import json
import sys
import time

# --- COLORS ---
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
BOLD = "\033[1m"
RESET = "\033[0m"

# --- SETTINGS ---
DEFAULT_HOST = "http://localhost:11434"
TEST_PROMPT = "Write a detailed 500-word essay about the importance of artificial intelligence in modern medicine."
AVAILABLE_CONTEXTS = [512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576]


def format_size(size_bytes):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def list_models(base_url):
    tags_url = f"{base_url}/api/tags"
    try:
        response = requests.get(tags_url, timeout=10)
        response.raise_for_status()
        data = response.json()
    except requests.ConnectionError:
        print(f"Error: could not connect to Ollama server at {base_url}")
        sys.exit(1)
    except Exception as e:
        print(f"Error listing models: {e}")
        sys.exit(1)

    models = []
    for m in data.get("models", []):
        name = m.get("name", "???")
        details = m.get("details", {})
        param_size = details.get("parameter_size", "?")
        quant = details.get("quantization_level", "?")
        family = details.get("family", "?")
        size_bytes = m.get("size", 0)
        size_str = format_size(size_bytes) if size_bytes else "?"
        models.append({
            "name": name, "param_size": param_size, "quant": quant,
            "family": family, "size": size_str,
        })

    return models


def get_max_context(model_name, base_url):
    try:
        response = requests.post(f"{base_url}/api/show", json={"name": model_name}, timeout=10)
        response.raise_for_status()
        data = response.json()
    except Exception:
        return None

    model_info = data.get("model_info", {})
    for key, value in model_info.items():
        if key.endswith(".context_length") and isinstance(value, int):
            return value
    return None


def parse_selection(text, maximum):
    text = text.strip()
    if text in ("*", "all"):
        return list(range(maximum))

    indices = set()
    parts = text.split(",")
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            tokens = part.split("-", 1)
            start, end = int(tokens[0]), int(tokens[1])
            if start < 1 or end > maximum or start > end:
                return None
            indices.update(range(start - 1, end))
        else:
            val = int(part)
            if val < 1 or val > maximum:
                return None
            indices.add(val - 1)

    return sorted(indices) if indices else None


def select_models(models_info):
    print("Available models on server:")
    name_max = max(len(m["name"]) for m in models_info)
    for i, m in enumerate(models_info, 1):
        print(f"  {i:>2}) {m['name']:<{name_max}}  {m['family']:<10} {m['param_size']:>5} {m['quant']:<6} {m['size']:>10}")
    print()

    while True:
        text = input("Select models (e.g.: 1,3 or 1-3 or * for all): ")
        try:
            indices = parse_selection(text, len(models_info))
            if indices is not None:
                names = [models_info[i]["name"] for i in indices]
                print(f"  -> Selected: {', '.join(names)}\n")
                return names
        except ValueError:
            pass
        print("  Invalid input. Try again.")


def parse_custom_contexts(text):
    contexts = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        val = int(part)
        if val > 0:
            contexts.add(val)
    return sorted(contexts) if contexts else None


def select_contexts():
    print("Available context sizes:")
    for i, ctx in enumerate(AVAILABLE_CONTEXTS, 1):
        print(f"  {i:>2}) {ctx:>6}")
    print()

    while True:
        text = input("Select contexts (e.g.: 1,3-5 or * for all, or type sizes like 4096,150000): ")
        try:
            indices = parse_selection(text, len(AVAILABLE_CONTEXTS))
            if indices is not None:
                contexts = [AVAILABLE_CONTEXTS[i] for i in indices]
                print(f"  -> Selected: {', '.join(str(c) for c in contexts)}\n")
                return contexts
        except ValueError:
            pass
        try:
            custom = parse_custom_contexts(text)
            if custom is not None:
                print(f"  -> Selected: {', '.join(str(c) for c in custom)}\n")
                return custom
        except ValueError:
            pass
        print("  Invalid input. Try again.")


def unload_model(model, base_url):
    try:
        requests.post(
            f"{base_url}/api/generate",
            json={"model": model, "prompt": "", "keep_alive": 0},
            timeout=30,
        )
    except Exception:
        pass


def run_single_test(model, ctx_size, base_url):
    generate_url = f"{base_url}/api/generate"
    payload = {
        "model": model,
        "prompt": TEST_PROMPT,
        "stream": True,
        "options": {
            "num_ctx": ctx_size
        }
    }

    t_start = time.monotonic()
    ttft = None
    data = None
    token_count = 0

    with requests.post(generate_url, json=payload, timeout=600, stream=True) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line:
                continue
            chunk = json.loads(line)
            if chunk.get("done"):
                data = chunk
                break
            if chunk.get("response"):
                if ttft is None:
                    ttft = time.monotonic() - t_start
                token_count += 1
                elapsed = time.monotonic() - t_start
                print(f"\r  ctx={ctx_size}: {token_count} tokens generated ({elapsed:.1f}s)...", end="", flush=True)

    print("\r" + " " * 60 + "\r", end="", flush=True)

    if data is None:
        return None

    ttft = ttft or 0.0

    prompt_eval_count = data.get("prompt_eval_count", 0)
    prompt_eval_ns = data.get("prompt_eval_duration", 0)
    prompt_eval_s = prompt_eval_ns / 1_000_000_000
    prompt_tps = prompt_eval_count / prompt_eval_s if prompt_eval_s > 0 else 0

    eval_count = data.get("eval_count", 0)
    eval_duration_ns = data.get("eval_duration", 0)
    eval_duration_s = eval_duration_ns / 1_000_000_000
    gen_tps = eval_count / eval_duration_s if eval_duration_s > 0 else 0

    vram_bytes = 0
    vram_str = "?"
    try:
        ps_resp = requests.get(f"{base_url}/api/ps", timeout=10)
        ps_resp.raise_for_status()
        for m in ps_resp.json().get("models", []):
            if m.get("name") == model:
                vram_bytes = m.get("size_vram", 0)
                vram_str = format_size(vram_bytes)
                break
    except Exception:
        pass

    return {
        "ctx": ctx_size,
        "vram": vram_str,
        "vram_bytes": vram_bytes,
        "ttft": ttft,
        "prompt_tokens": prompt_eval_count,
        "prompt_tps": prompt_tps,
        "gen_tokens": eval_count,
        "gen_tps": gen_tps,
        "gen_time": eval_duration_s,
    }


def print_result_row(result):
    r = result
    print(
        f"{r['ctx']:<10} | {r['vram']:<10} | {r['ttft']:<9.3f} | {r['prompt_tokens']:<10} | {r['prompt_tps']:<11.2f} | "
        f"{r['gen_tokens']:<8} | {r['gen_tps']:<9.2f} | {r['gen_time']:<10.2f}"
    )


def estimate_vram(results, target_ctx):
    points = [(r["ctx"], r["vram_bytes"]) for r in results if r["vram_bytes"] > 0]
    if len(points) < 2:
        return None
    ctx1, vram1 = points[-2]
    ctx2, vram2 = points[-1]
    if ctx2 == ctx1:
        return None
    rate = (vram2 - vram1) / (ctx2 - ctx1)
    estimated = vram2 + rate * (target_ctx - ctx2)
    return max(0, estimated)


def run_benchmark(model, contexts, base_url):
    print(f"\n{'=' * 55}")
    print(f"  Benchmark: {model}")
    print(f"{'=' * 55}")
    header = (
        f"{'Context':<10} | {'VRAM':<10} | {'TTFT (s)':<9} | {'Prompt tk':<10} | {'Prompt t/s':<11} | "
        f"{'Gen tk':<8} | {'Gen t/s':<9} | {'Gen time':<10}"
    )
    print(header)
    print("-" * len(header))

    results = []
    last_ok = None

    for ctx_size in sorted(contexts):
        est = estimate_vram(results, ctx_size)
        if est is not None:
            print(f"  {YELLOW}Estimated VRAM for ctx={ctx_size}: {format_size(est)}{RESET}")

        unload_model(model, base_url)
        try:
            result = run_single_test(model, ctx_size, base_url)
            if result is None:
                print(f"{'Error':<10} | ctx={ctx_size}: no final response received")
                continue
            print_result_row(result)
            results.append(result)
            last_ok = ctx_size

        except Exception as e:
            print(f"{'Error':<10} | ctx={ctx_size}: {e}")

            if last_ok is not None:
                low = last_ok
                high = ctx_size
                print(f"\n  Binary search for max context between {low} and {high}...")

                while high - low > 256:
                    mid = ((low + high) // 2 // 256) * 256
                    if mid == low:
                        break

                    est = estimate_vram(results, mid)
                    if est is not None:
                        print(f"  {YELLOW}Estimated VRAM for ctx={mid}: {format_size(est)}{RESET}")

                    unload_model(model, base_url)
                    try:
                        result = run_single_test(model, mid, base_url)
                        if result is None:
                            high = mid
                        else:
                            print_result_row(result)
                            results.append(result)
                            low = mid
                    except Exception:
                        print(f"{'Error':<10} | ctx={mid}: failed")
                        high = mid

                print(f"  Max working context: {GREEN}{low}{RESET}")
            break

    return results


def show_comparison(all_results):
    models = list(all_results.keys())
    col_w = max(max(len(m) for m in models), 12)

    for metric_key, metric_label in [("gen_tps", "GEN TOKENS/SEC"), ("prompt_tps", "PROMPT TOKENS/SEC"), ("ttft", "TTFT (SECONDS)")]:
        print(f"\n{'=' * 55}")
        print(f"  {metric_label} COMPARISON")
        print(f"{'=' * 55}")

        header = f"{'Context':<12}"
        for m in models:
            header += f" | {m:>{col_w}}"
        print(header)
        print("-" * len(header))

        all_ctx = set()
        for results in all_results.values():
            for r in results:
                all_ctx.add(r["ctx"])

        for ctx in sorted(all_ctx):
            row_vals = {}
            for m in models:
                for r in all_results[m]:
                    if r["ctx"] == ctx:
                        row_vals[m] = r[metric_key]
                        break

            valid = {m: v for m, v in row_vals.items() if v is not None}
            if valid:
                higher_is_better = metric_key != "ttft"
                best_m = max(valid, key=valid.get) if higher_is_better else min(valid, key=valid.get)
                worst_m = min(valid, key=valid.get) if higher_is_better else max(valid, key=valid.get)
            else:
                best_m = worst_m = None

            line = f"{ctx:<12}"
            fmt = ".3f" if metric_key == "ttft" else ".2f"
            for m in models:
                val = row_vals.get(m)
                if val is not None:
                    formatted = f"{val:>{col_w}{fmt}}"
                    if len(valid) > 1 and m == best_m:
                        line += f" | {GREEN}{formatted}{RESET}"
                    elif len(valid) > 1 and m == worst_m:
                        line += f" | {RED}{formatted}{RESET}"
                    else:
                        line += f" | {formatted}"
                else:
                    line += f" | {'---':>{col_w}}"
            print(line)

    print()
    averages = {}
    for m in models:
        values = [r["gen_tps"] for r in all_results[m] if r["gen_tps"] > 0]
        if values:
            averages[m] = sum(values) / len(values)

    if averages:
        best = max(averages, key=averages.get)
        print(f"Best average gen performance: {GREEN}{BOLD}{best} ({averages[best]:.2f} tokens/sec){RESET}")



def main():
    print(f"{BOLD}{'=' * 55}")
    print("  OLLAMA BENCHMARK - Performance Test")
    print(f"{'=' * 55}{RESET}")
    print()

    host_input = input(f"Ollama server host [{DEFAULT_HOST}]: ").strip()
    base_url = host_input if host_input else DEFAULT_HOST
    base_url = base_url.rstrip("/")
    print()

    models_info = list_models(base_url)
    if not models_info:
        print("No models found on server.")
        return

    selected_models = select_models(models_info)
    selected_contexts = select_contexts()

    print("Querying max context for each model...")
    max_contexts = {}
    for model in selected_models:
        max_ctx = get_max_context(model, base_url)
        max_contexts[model] = max_ctx
        if max_ctx:
            print(f"  {model}: {max_ctx}")
        else:
            print(f"  {model}: unknown (no limit applied)")
    print()

    bench_start = time.monotonic()

    all_results = {}
    for model in selected_models:
        max_ctx = max_contexts[model]
        if max_ctx:
            model_contexts = [c for c in selected_contexts if c <= max_ctx]
            skipped = [c for c in selected_contexts if c > max_ctx]
            if skipped:
                print(f"  Skipping contexts {skipped} for {model} (max: {max_ctx})")
        else:
            model_contexts = selected_contexts

        if not model_contexts:
            print(f"  No valid contexts for {model}, skipping.")
            continue

        results = run_benchmark(model, model_contexts, base_url)
        all_results[model] = results

    if len(all_results) > 1:
        show_comparison(all_results)

    elapsed = time.monotonic() - bench_start
    minutes, seconds = divmod(int(elapsed), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        time_str = f"{hours}h {minutes}m {seconds}s"
    elif minutes:
        time_str = f"{minutes}m {seconds}s"
    else:
        time_str = f"{elapsed:.1f}s"

    print(f"\n--- END OF TESTS (total time: {BOLD}{time_str}{RESET}) ---")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nBenchmark cancelled.")
        sys.exit(0)
