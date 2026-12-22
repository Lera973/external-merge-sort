from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, csv, io, json, tempfile, itertools, webbrowser
from .sorting import external_sort, merge_sorted_files, read_input, HEADER

ROOT = Path(__file__).resolve().parents[1]
DEMO_KEYS = [7, 2, 7, -1, 5, 2, 0, 7, -1, 4, 2, 9]


def demo_csv():
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(HEADER)
    writer.writerows((key, f"Запись {i:02}") for i, key in enumerate(DEMO_KEYS))
    return stream.getvalue()


def run_request(payload):
    if not isinstance(payload, dict):
        raise ValueError("Ожидается объект запроса")
    mode = payload.get("mode", "sort")
    data = demo_csv() if payload.get("demo") else payload.get("csv", "")
    if not isinstance(data, str) or len(data.encode("utf-8")) > 4 * 1024 * 1024:
        raise ValueError("Размер CSV должен быть не больше 4 МиБ")
    with tempfile.TemporaryDirectory(prefix="sort_web_") as directory:
        root = Path(directory)
        source = root / "вход.csv"
        source.write_text(data, encoding="utf-8", newline="")
        target = root / "результат.csv"
        before = list(itertools.islice(read_input(source), 25))
        if mode == "merge_demo":
            sources = []
            for i, records in enumerate(
                [
                    [(1, "А0"), (2, "А1"), (2, "А2"), (9, "А3")],
                    [(0, "Б0"), (2, "Б1"), (7, "Б2")],
                ]
            ):
                p = root / f"серия_{i}.csv"
                with p.open("w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(HEADER)
                    w.writerows(records)
                sources.append(p)
            before = [list(read_input(p)) for p in sources]
            stats = merge_sorted_files(sources, target)
            stats.stages = [
                {"kind": "pass", "name": "Прямое слияние", "inputs": 2, "outputs": 1}
            ]
        elif mode == "sort":
            stats = external_sort(
                source,
                target,
                payload.get("chunk", 4),
                payload.get("fan", 2),
                trace=True,
            )
        else:
            raise ValueError("Неизвестная операция")
        return {
            "before": before,
            "after": list(itertools.islice(read_input(target), 25)),
            "stats": stats.dict(),
            "csv": target.read_text(encoding="utf-8"),
            "mode": mode,
        }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, data, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.send(
                200,
                (ROOT / "src/interface.html").read_bytes(),
                "text/html; charset=utf-8",
            )
        elif self.path == "/example.csv":
            self.send(
                200, ("\ufeff" + demo_csv()).encode("utf-8"), "text/csv; charset=utf-8"
            )
        else:
            self.send(404, b"Not found", "text/plain")

    def do_POST(self):
        if self.path != "/run":
            self.send(404, b"Not found", "text/plain")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16 * 1024 * 1024:
                raise ValueError("Недопустимый размер запроса")
            result = run_request(json.loads(self.rfile.read(size)))
            self.send(
                200,
                json.dumps(result, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        except (ValueError, OSError, UnicodeError, csv.Error) as error:
            self.send(
                400,
                json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8772)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Программа открыта по адресу http://127.0.0.1:{args.port}", flush=True)
    if not args.no_browser:
        webbrowser.open(f"http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
