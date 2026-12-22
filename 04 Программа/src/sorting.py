"""Серии ограниченной длины и многошаговое слияние с минимальной кучей."""

from contextlib import ExitStack
from dataclasses import dataclass, field, asdict
from pathlib import Path
import csv
import heapq
import os
import tempfile
import time

HEADER = ["ключ", "значение"]
MAX_VALUE = 4096
csv.field_size_limit(65536)


@dataclass
class Statistics:
    rows: int = 0
    initial_runs: int = 0
    merge_passes: int = 0
    max_chunk_rows: int = 0
    max_open_inputs: int = 0
    read_bytes: int = 0
    written_bytes: int = 0
    peak_auxiliary_bytes: int = 0
    seconds: float = 0
    stages: list = field(default_factory=list)

    def dict(self):
        return asdict(self)


def read_input(path):
    """Читать по записи: UTF-8 с необязательным BOM, две колонки."""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        if next(reader, None) != HEADER:
            raise ValueError("Нужен заголовок CSV: ключ,значение")
        for number, row in enumerate(reader, 2):
            if len(row) != 2:
                raise ValueError(f"Запись {number}: ожидаются две колонки")
            key, value = row
            if (
                len(key) > 21
                or not key
                or not key.lstrip("+-").isascii()
                or not key.lstrip("+-").isdigit()
            ):
                raise ValueError(f"Запись {number}: ключ должен быть целым числом")
            number_key = int(key)
            if not -(2**63) <= number_key < 2**63:
                raise ValueError(f"Запись {number}: ключ вне диапазона int64")
            if len(value) > MAX_VALUE:
                raise ValueError(
                    f"Запись {number}: значение длиннее {MAX_VALUE} символов"
                )
            yield number_key, value


def read_run(path):
    with Path(path).open(encoding="utf-8", newline="") as file:
        for key, order, value in csv.reader(file):
            yield int(key), int(order), value


def merge_iterators(iterators):
    """Куча содержит не более одной текущей записи каждого потока."""
    heap = []
    for source, iterator in enumerate(iterators):
        record = next(iterator, None)
        if record is not None:
            key, order, value = record
            heapq.heappush(heap, (key, order, source, value))
    while heap:
        key, order, source, value = heapq.heappop(heap)
        yield key, order, value
        record = next(iterators[source], None)
        if record is not None:
            next_key, next_order, next_value = record
            heapq.heappush(heap, (next_key, next_order, source, next_value))


def write_run(path, records):
    with Path(path).open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        for record in records:
            writer.writerow(record)


def checked_paths(inputs, output):
    sources = [Path(p).resolve() for p in inputs]
    target = Path(output).resolve()
    if target in sources:
        raise ValueError("Выходной файл должен отличаться от входного")
    if target.exists():
        raise FileExistsError("Выходной файл уже существует; выберите новое имя")
    if not target.parent.is_dir():
        raise ValueError("Папка результата не существует")
    for path in sources:
        if not path.is_file():
            raise ValueError(f"Входной файл не найден: {path.name}")
    return sources, target


def publish(temporary, target):
    """Создать конечное имя без перезаписи; файлы находятся на одном томе."""
    try:
        os.link(temporary, target)
    except FileExistsError:
        raise FileExistsError("Выходной файл появился во время работы; он сохранён")
    except OSError as error:
        raise OSError(
            "Не удалось опубликовать результат. Нужна локальная файловая система с жёсткими ссылками (например NTFS)."
        ) from error


def external_sort(source, output, chunk_rows=20000, fan_in=8, trace=False):
    if (
        isinstance(chunk_rows, bool)
        or not isinstance(chunk_rows, int)
        or not 1 <= chunk_rows <= 250000
    ):
        raise ValueError("Размер серии должен быть целым от 1 до 250000")
    if isinstance(fan_in, bool) or not isinstance(fan_in, int) or not 2 <= fan_in <= 32:
        raise ValueError("Число входов слияния должно быть целым от 2 до 32")
    sources, target = checked_paths([source], output)
    stats = Statistics(read_bytes=sources[0].stat().st_size)
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="sort_", dir=target.parent) as directory:
        work = Path(directory)
        runs, chunk = [], []
        live_bytes = 0

        def spill():
            nonlocal live_bytes
            chunk.sort(key=lambda record: record[0])
            path = work / f"initial_{len(runs):06}.csv"
            write_run(path, chunk)
            size = path.stat().st_size
            live_bytes += size
            stats.written_bytes += size
            stats.peak_auxiliary_bytes = max(stats.peak_auxiliary_bytes, live_bytes)
            runs.append(path)
            stats.max_chunk_rows = max(stats.max_chunk_rows, len(chunk))
            if trace and len(runs) <= 40:
                stats.stages.append(
                    {
                        "kind": "run",
                        "name": f"Серия {len(runs)}",
                        "rows": len(chunk),
                        "keys": [r[0] for r in chunk[:20]],
                    }
                )
            chunk.clear()

        for order, (key, value) in enumerate(read_input(sources[0])):
            chunk.append((key, order, value))
            stats.rows += 1
            if len(chunk) == chunk_rows:
                spill()
        if chunk:
            spill()
        stats.initial_runs = len(runs)
        while len(runs) > 1:
            stats.merge_passes += 1
            following = []
            for group_number, first in enumerate(range(0, len(runs), fan_in)):
                group = runs[first : first + fan_in]
                if len(group) == 1:
                    following.append(group[0])
                    continue
                merged = work / f"pass_{stats.merge_passes}_{group_number}.csv"
                stats.max_open_inputs = max(stats.max_open_inputs, len(group))
                with ExitStack() as stack:
                    streams = [read_run(path) for path in group]
                    for stream in streams:
                        stack.callback(stream.close)
                    write_run(merged, merge_iterators(streams))
                size = merged.stat().st_size
                old_size = sum(path.stat().st_size for path in group)
                stats.read_bytes += old_size
                stats.written_bytes += size
                stats.peak_auxiliary_bytes = max(
                    stats.peak_auxiliary_bytes, live_bytes + size
                )
                for path in group:
                    path.unlink()
                live_bytes += size - old_size
                following.append(merged)
            if trace:
                stats.stages.append(
                    {
                        "kind": "pass",
                        "name": f"Проход {stats.merge_passes}",
                        "inputs": len(runs),
                        "outputs": len(following),
                    }
                )
            runs = following
        ready = work / "result.csv"
        with ready.open("x", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(HEADER)
            if runs:
                stats.read_bytes += runs[0].stat().st_size
                for key, _, value in read_run(runs[0]):
                    writer.writerow((key, value))
        size = ready.stat().st_size
        stats.written_bytes += size
        stats.peak_auxiliary_bytes = max(stats.peak_auxiliary_bytes, live_bytes + size)
        publish(ready, target)
    stats.seconds = time.perf_counter() - started
    return stats


def sorted_records(path, source_number):
    previous = None
    for order, (key, value) in enumerate(read_input(path)):
        if previous is not None and key < previous:
            raise ValueError(
                f"Файл {Path(path).name} не отсортирован по возрастанию ключа"
            )
        previous = key
        yield key, (source_number, order), value


def merge_sorted_files(inputs, output):
    if not 1 <= len(inputs) <= 32:
        raise ValueError("Для прямого слияния нужно от 1 до 32 файлов")
    sources, target = checked_paths(inputs, output)
    stats = Statistics(
        initial_runs=len(sources),
        max_open_inputs=len(sources),
        read_bytes=sum(p.stat().st_size for p in sources),
    )
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="merge_", dir=target.parent) as directory:
        ready = Path(directory) / "result.csv"
        with ExitStack() as stack, ready.open(
            "x", encoding="utf-8-sig", newline=""
        ) as file:
            streams = [sorted_records(p, i) for i, p in enumerate(sources)]
            for stream in streams:
                stack.callback(stream.close)
            writer = csv.writer(file)
            writer.writerow(HEADER)
            for key, _, value in merge_iterators(streams):
                writer.writerow((key, value))
                stats.rows += 1
        stats.written_bytes = stats.peak_auxiliary_bytes = ready.stat().st_size
        stats.merge_passes = 1 if len(sources) > 1 else 0
        publish(ready, target)
    stats.seconds = time.perf_counter() - started
    return stats


def memory_sort(source, output):
    sources, target = checked_paths([source], output)
    started = time.perf_counter()
    records = list(read_input(sources[0]))
    records.sort(key=lambda r: r[0])
    with tempfile.TemporaryDirectory(prefix="memory_", dir=target.parent) as directory:
        ready = Path(directory) / "result.csv"
        with ready.open("x", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(HEADER)
            writer.writerows(records)
        size = ready.stat().st_size
        publish(ready, target)
    return Statistics(
        rows=len(records),
        max_chunk_rows=len(records),
        read_bytes=sources[0].stat().st_size,
        written_bytes=size,
        peak_auxiliary_bytes=size,
        seconds=time.perf_counter() - started,
    )
