import os
import random
from nqueens_sat import NQueensSATSolver
from nqueens_min_conflicts import NQueensMinConflicts
from board_renderer import BoardRenderer
from experiment_runner import ExperimentRunner

# Luôn lưu kết quả vào thư mục results nằm bên trong thư mục chứa main.py (task1/results)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(BASE_DIR, "results")


def main():
    renderer = BoardRenderer()

    while True:
        print("\n================ TASK 1: N-QUEENS SOLVER ================")
        print("1. Giải bằng SAT (Glucose3) & hiển thị bàn cờ")
        print("2. Giải bằng Min-Conflicts & xem từng bước / đồ thị")
        print("3. So sánh trực quan song song (Standard vs Max-Conflicts)")
        print("4. Chạy toàn bộ thí nghiệm & xuất CSV + Biểu đồ báo cáo")
        print("0. Thoát")
        choice = input("Chọn chức năng (0-4): ").strip()

        if choice == "0":
            break

        elif choice == "1":
            try:
                n = int(input("Nhập N (N >= 4): "))
            except ValueError:
                print("Vui lòng nhập số nguyên hợp lệ.")
                continue

            solver = NQueensSATSolver(n)
            queens, clauses, c_time, s_time = solver.solve()
            print(f"Số mệnh đề: {clauses} (Khớp công thức: {NQueensSATSolver.expected_clause_count(n)})")
            print(f"Thời gian sinh CNF: {c_time:.6f}s | Thời gian Glucose3 giải: {s_time:.6f}s")
            if queens and n <= 12:
                renderer.render_static(queens, title=f"Glucose3 SAT Solution (N={n})")
            elif queens:
                print("Tìm thấy nghiệm hợp lệ (N > 12 nên không vẽ bàn cờ).")
            else:
                print("Vô nghiệm.")

        elif choice == "2":
            try:
                n = int(input("Nhập N (N >= 4): "))
            except ValueError:
                print("Vui lòng nhập số nguyên hợp lệ.")
                continue

            print("Chọn chế độ: 1. standard | 2. max_conflicts | 3. max_conflicts_tabu")
            m_map = {"1": "standard", "2": "max_conflicts", "3": "max_conflicts_tabu"}
            mode = m_map.get(input("Nhập số (1-3): ").strip(), "standard")

            # Giới hạn 50 bước nếu N nhỏ để demo/xuất GIF nhanh; N lớn dùng mặc định
            demo_steps = 50 if n <= BoardRenderer.MAX_ANIMATION_N else NQueensMinConflicts.DEFAULT_MAX_STEPS
            mc = NQueensMinConflicts(n, max_steps=demo_steps)
            ok, _, steps, elapsed = mc.solve(mode=mode, record_history=True)
            print(f"Trạng thái: {'Thành công' if ok else 'Kẹt/Chưa xong'} | Số bước: {steps} | Thời gian: {elapsed:.6f}s")

            if n <= BoardRenderer.MAX_ANIMATION_N:
                save_gif = input("Lưu thành GIF? (y/n): ").strip().lower() == "y"
                if save_gif:
                    print("Đang xuất GIF, vui lòng chờ vài giây...")
                gif_path = os.path.join(RESULTS_DIR, f"min_conf_{mode}_n{n}.gif") if save_gif else None
                renderer.animate_min_conflicts(mc.history, method_name=mode, delay_ms=400, save_gif=gif_path)
            else:
                renderer.plot_conflicts_curve({mode: mc.history}, n=n)

        elif choice == "3":
            try:
                n = int(input("Nhập N (khuyên dùng 4 đến 10): "))
            except ValueError:
                print("Vui lòng nhập số nguyên hợp lệ.")
                continue

            init_state = [random.randint(0, n - 1) for _ in range(n)]
            # Giới hạn max_steps=50 khi demo song song để tránh tạo GIF quá nặng
            mc1 = NQueensMinConflicts(n, max_steps=50)
            mc2 = NQueensMinConflicts(n, max_steps=50)
            ok1, _, s1, _ = mc1.solve(mode="standard", initial_state=init_state, seed=42, record_history=True)
            ok2, _, s2, _ = mc2.solve(mode="max_conflicts", initial_state=init_state, seed=42, record_history=True)

            print(
                f"Standard: {'Thành công' if ok1 else 'Kẹt'} ({s1} bước) | "
                f"Max-Conflicts: {'Thành công' if ok2 else 'Kẹt'} ({s2} bước)"
            )
            save_gif = input("Lưu thành GIF? (y/n): ").strip().lower() == "y"
            if save_gif:
                print("Đang xuất GIF, vui lòng chờ vài giây...")
            gif_path = os.path.join(RESULTS_DIR, f"compare_n{n}.gif") if save_gif else None
            renderer.animate_side_by_side(
                mc1.history, mc2.history,
                title_left="Standard", title_right="Max-Conflicts",
                delay_ms=450, save_gif=gif_path,
            )

        elif choice == "4":
            runner = ExperimentRunner(output_dir=RESULTS_DIR)
            runner.run_sat_experiments()
            runner.run_min_conflicts_experiments()
            runner.generate_report_figures()
            print(f"\nHoàn tất! Kiểm tra thư mục '{RESULTS_DIR}' để lấy file CSV và biểu đồ.")

        else:
            print("Lựa chọn không hợp lệ.")


if __name__ == "__main__":
    main()