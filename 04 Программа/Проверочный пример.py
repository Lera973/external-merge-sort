"""Контрольный пример с вызовом функций проекта."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from src.sorting import external_sort, read_input
with TemporaryDirectory() as directory:
    source = Path(directory) / 'вход.csv'
    output = Path(directory) / 'результат.csv'
    source.write_text('ключ,значение\n3,в\n1,а\n3,г\n2,б\n', encoding='utf-8')
    stats = external_sort(source, output, chunk_rows=2, fan_in=2)
    result = {'серий': stats.initial_runs, 'проходов': stats.merge_passes,
              'записи': [list(row) for row in read_input(output)]}
print(json.dumps(result, ensure_ascii=False, indent=2))
