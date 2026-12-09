# Kakuro CSP Solver

Bộ giải bài toán Kakuro bằng mô hình **Constraint Satisfaction Problem (CSP)** theo kiến trúc Hướng đối tượng (OOP), kết hợp:

- **Lan truyền ràng buộc:** Binary AC-3 (`Alldiff`) + Generalized Arc Consistency (GAC bằng quy hoạch động bitmask cho ràng buộc Tổng + `Alldiff`).
- **Tìm kiếm quay lui:** Backtracking Search tích hợp Maintaining Arc Consistency (MAC).
- **Heuristic (Lecture 08):** MRV (Minimum Remaining Values), Degree Heuristic (DH) và LCV (Least Constraining Value).

## Yêu cầu hệ thống

- Python 3.9+ (chỉ dùng thư viện chuẩn, bao gồm `tkinter`, không cần `pip install`).
- Tương thích macOS (bao gồm macOS 13.7.8 Intel Core i5) và Windows.

## Cấu trúc dự án

- `models.py`: `Cell`, `BlockCell`, `ClueCell`, `VariableCell`, `Run`, `KakuroBoard`.
- `solver.py`: `SolverEvent`, `SolverMetrics`, `KakuroCSPSolver`.
- `benchmark.py`: `BenchmarkRunner` đánh giá tính đúng đắn, độ ổn định và hiệu năng.
- `ui.py`: `KakuroVisualizerApp` hiển thị miền giá trị, lan truyền ràng buộc và quá trình Backtracking.
- `main.py`: Điểm khởi chạy chương trình.

## Cách chạy

```bash
# Mở giao diện trực quan hóa (kèm in kết quả benchmark ra terminal)
python3 main.py

# Chỉ chạy đánh giá benchmark 10 lần trên terminal
python3 main.py --benchmark-only --repeats 10
```
