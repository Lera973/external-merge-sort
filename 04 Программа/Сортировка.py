"""Командный запуск внешней сортировки и прямого слияния."""

import argparse, csv
import json
from src.sorting import external_sort, merge_sorted_files


def main():
    parser = argparse.ArgumentParser(
        description="Стабильная сортировка и слияние CSV с колонками ключ,значение"
    )
    tasks = parser.add_subparsers(dest="command", required=True)
    sort = tasks.add_parser("sort", help="Внешняя сортировка файла")
    sort.add_argument("input")
    sort.add_argument("output")
    sort.add_argument(
        "--chunk", type=int, default=20000, help="Максимум записей начальной серии"
    )
    sort.add_argument(
        "--fan-in", type=int, default=8, help="Максимум одновременно сливаемых серий"
    )
    merge = tasks.add_parser(
        "merge", help="Слияние уже отсортированных файлов в порядке аргументов"
    )
    merge.add_argument("output")
    merge.add_argument("inputs", nargs="+")
    args = parser.parse_args()
    try:
        result = (
            external_sort(args.input, args.output, args.chunk, args.fan_in)
            if args.command == "sort"
            else merge_sorted_files(args.inputs, args.output)
        )
        print(json.dumps(result.dict(), ensure_ascii=False, indent=2))
    except (OSError, ValueError, UnicodeError, csv.Error) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
