"""Воспроизводимый опыт. Нужен psutil; основная программа работает без него."""

from pathlib import Path
from dataclasses import asdict
import csv, hashlib, json, os, platform, random, subprocess, sys, tempfile, time, argparse, statistics
from src.sorting import external_sort, memory_sort, read_input, HEADER


def generate(path, n, seed):
    rng = random.Random(seed)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        for i in range(n):
            writer.writerow((rng.randrange(-10000, 10001), f"строка_{i:09}"))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_reference(path, n):
    previous = None
    count = 0
    seen = bytearray(n)
    for key, value in read_input(path):
        order = int(value.removeprefix("строка_"))
        pair = key, order
        if previous is not None and pair < previous:
            raise AssertionError("Нарушен порядок или стабильность")
        if not 0 <= order < n or seen[order]:
            raise AssertionError("Потеря или повтор записи")
        seen[order] = 1
        previous = pair
        count += 1
    assert count == n and all(seen)


def worker(args):
    source, output, result, method, fan = args
    stat = (
        memory_sort(source, output)
        if method == "memory"
        else external_sort(source, output, 20000, int(fan))
    )
    Path(result).write_text(json.dumps(stat.dict()), encoding="utf-8")


def main(out):
    import psutil

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Папка измерений должна быть пустой")
    records = []
    rng = random.Random(1124)
    with tempfile.TemporaryDirectory(prefix="sorting_benchmark_") as directory:
        work = Path(directory)
        for n in [100000, 500000, 1000000]:
            source = work / "input.csv"
            generate(source, n, 20261124 + n)
            cases = [("memory", 0, 1)]
            rest = [
                (m, f, r)
                for m, f in [("memory", 0), ("external", 2), ("external", 8)]
                for r in [1, 2, 3]
                if not (m == "memory" and r == 1)
            ]
            rng.shuffle(rest)
            cases += rest
            reference = None
            for order, (method, fan, repeat) in enumerate(cases, 1):
                target = work / "output.csv"
                result = work / "result.json"
                child = subprocess.Popen(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--worker",
                        str(source),
                        str(target),
                        str(result),
                        method,
                        str(fan),
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                process = psutil.Process(child.pid)
                peak = 0
                while child.poll() is None:
                    try:
                        peak = max(peak, process.memory_info().rss)
                    except psutil.NoSuchProcess:
                        pass
                    time.sleep(0.005)
                stdout, stderr = child.communicate()
                if child.returncode:
                    raise RuntimeError(stderr.decode("utf-8", errors="replace"))
                stat = json.loads(result.read_text())
                digest = sha(target)
                if reference is None:
                    validate_reference(target, n)
                    reference = digest
                assert (
                    digest == reference
                ), "Результат отличается от эталонной сортировки"
                row = {
                    "n": n,
                    "method": method,
                    "fan_in": fan,
                    "repeat": repeat,
                    "launch_order": order,
                    "peak_rss_mib": peak / 1024**2,
                    "input_bytes": source.stat().st_size,
                    "output_sha256": digest,
                    **{k: v for k, v in stat.items() if k != "stages"},
                }
                records.append(row)
                print(
                    f'{n}: {method}/{fan}, повтор {repeat}; {stat["seconds"]:.3f} с; {peak/1024**2:.1f} МиБ',
                    flush=True,
                )
                target.unlink()
                result.unlink()
    with (out / "Все измерения.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)
    summary = []
    for n in [100000, 500000, 1000000]:
        for method, fan in [("memory", 0), ("external", 2), ("external", 8)]:
            group = [
                r
                for r in records
                if r["n"] == n and r["method"] == method and r["fan_in"] == fan
            ]
            summary.append(
                {
                    "n": n,
                    "method": method,
                    "fan_in": fan,
                    "seconds_median": statistics.median(r["seconds"] for r in group),
                    "seconds_min": min(r["seconds"] for r in group),
                    "seconds_max": max(r["seconds"] for r in group),
                    "peak_rss_mib_max": max(r["peak_rss_mib"] for r in group),
                    **{
                        k: group[0][k]
                        for k in [
                            "input_bytes",
                            "initial_runs",
                            "merge_passes",
                            "read_bytes",
                            "written_bytes",
                            "peak_auxiliary_bytes",
                            "max_chunk_rows",
                            "max_open_inputs",
                        ]
                    },
                }
            )
    with (out / "Сводные результаты.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)
    environment = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "psutil": psutil.__version__,
        "source_sha256": sha(Path(__file__).parent / "src/sorting.py"),
        "seed": 20261124,
        "chunk_rows": 20000,
        "sizes": [100000, 500000, 1000000],
        "repeats": 3,
        "rss_poll_seconds": 0.005,
        "cache_reset": False,
        "timing": "Parsing, sorting/merging, writing, publication and temporary cleanup. Generation, process startup and validation excluded. RSS includes entire child process.",
    }
    (out / "Условия опыта.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Измерение времени и памяти сортировки"
    )
    parser.add_argument("--out", default="результаты/Повторный опыт")
    parser.add_argument("--worker", nargs=5)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker)
    else:
        main(args.out)
