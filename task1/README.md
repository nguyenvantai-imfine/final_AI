# Task 1: N-Queens Problem (Propositional Logic & Local Search)

## 1. Cấu trúc thư mục
```text
task1/
├── utils.py                  # Hàm kiểm tra nghiệm dùng chung
├── nqueens_sat.py            # Lớp NQueensSATSolver (PySAT / Glucose3)
├── nqueens_min_conflicts.py  # Lớp NQueensMinConflicts (Standard + Heuristics + O(1) counters)
├── board_renderer.py         # Lớp BoardRenderer (vẽ tĩnh, animation, GIF, đồ thị xung đột)
├── experiment_runner.py      # Lớp ExperimentRunner (chạy thí nghiệm, xuất CSV & biểu đồ)
├── main.py                   # Giao diện CLI chọn thuật toán, N và chạy thí nghiệm
├── queen.png                 # (Tùy chọn) Icon quân hậu, tự động fallback nếu thiếu
├── requirements.txt          # Danh sách thư viện cần cài đặt
├── README.md                 # Hướng dẫn cài đặt và chạy
└── results/                  # Tự động tạo khi chạy (chứa file CSV, PNG, GIF)
```

## 2. Cài đặt môi trường (khuyên dùng venv)
Di chuyển vào thư mục `task1`, tạo môi trường ảo và cài đặt thư viện:

```bash
cd task1
python -m venv venv

# Kích hoạt môi trường ảo trên Windows:
venv\Scripts\activate

# Kích hoạt môi trường ảo trên macOS / Linux:
source venv/bin/activate

# Cài đặt thư viện:
pip install -r requirements.txt
```

## 3. Cách chạy chương trình
Chạy file chính `main.py`:

```bash
python main.py
```

Chọn chức năng từ menu hiển thị trên Terminal:
* **1 – SAT (Glucose3):** Nhập $N \ge 4$, hiển thị số mệnh đề CNF, thời gian sinh CNF, thời gian giải và vẽ bàn cờ tĩnh (với $N \le 12$).
* **2 – Min-Conflicts:** Nhập $N$ và chọn 1 trong 3 chế độ (`standard`, `max_conflicts`, `max_conflicts_tabu`) để xem mô phỏng từng bước / xuất GIF (khi $N \le 12$) hoặc vẽ đồ thị giảm xung đột (khi $N > 12$).
* **3 – So sánh song song:** Hiển thị trực quan `Standard` và `Max-Conflicts` chạy cạnh nhau từ cùng một trạng thái khởi tạo (có tùy chọn xuất GIF).
* **4 – Chạy toàn bộ thí nghiệm:** Tự động chạy thực nghiệm cho cả SAT và Min-Conflicts, xuất toàn bộ dữ liệu `.csv` và biểu đồ báo cáo (Hình 1, 2, 3) vào thư mục `task1/results/`.