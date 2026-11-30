from argparse import ArgumentParser
from pathlib import Path
from signal import SIGTERM, signal
from tempfile import TemporaryDirectory

from reader.server import main as serve_reader


def interrupt(_signum, _frame):
    raise KeyboardInterrupt


def main(argv=None):
    parser = ArgumentParser(description="启动自然馆阅图工作台")
    parser.add_argument("host", choices=("127.0.0.1",))
    parser.add_argument("port", type=int)
    options = parser.parse_args(argv)
    sample = Path(__file__).resolve().parent / "samples" / "workday.json"
    signal(SIGTERM, interrupt)
    try:
        with TemporaryDirectory(prefix="museum-workbench-") as directory:
            state = Path(directory)
            return serve_reader([
                "--source", str(state / "source.sqlite3"),
                "--reader", str(state / "reader.sqlite3"),
                "--sample", str(sample),
                "--port", str(options.port),
            ])
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
