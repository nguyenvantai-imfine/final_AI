import argparse
import tkinter as tk

from benchmark import BenchmarkRunner
from ui import KakuroVisualizerApp


def main() -> None:
    parser = argparse.ArgumentParser(description="Kakuro CSP Solver (AC-3/GAC + Backtracking)")
    parser.add_argument(
        "--benchmark-only",
        action="store_true",
        help="Chỉ chạy benchmark trên terminal mà không mở giao diện đồ họa.",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=10,
        help="Số lần lặp benchmark cho mỗi cấu hình (mặc định: 10).",
    )
    args = parser.parse_args()

    if args.benchmark_only:
        print(BenchmarkRunner.run_suite(repeats=args.repeats))
        return

    print(BenchmarkRunner.run_suite(repeats=5))
    root = tk.Tk()
    KakuroVisualizerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()