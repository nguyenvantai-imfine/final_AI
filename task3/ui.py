import sys
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, Generator, Optional

from benchmark import BenchmarkRunner
from models import BlockCell, ClueCell, Coord, KakuroBoard, VariableCell
from solver import KakuroCSPSolver, SolverEvent


class KakuroVisualizerApp:
    """Giao diện đồ họa trực quan hóa miền giá trị, lan truyền ràng buộc và Backtracking."""

    COLORS = {
        "bg": "#F4F6F9",
        "block": "#64748B",
        "clue_bg": "#CBD5E1",
        "clue_line": "#334155",
        "clue_text": "#0F172A",
        "cell_bg": "#FFFFFF",
        "cell_border": "#475569",
        "assigned_bg": "#DCFCE7",
        "assigned_text": "#166534",
        "select_bg": "#DBEAFE",
        "prune_ac3_bg": "#FEF08A",
        "prune_gac_bg": "#FED7AA",
        "conflict_bg": "#FECACA",
        "backtrack_bg": "#E9D5FF",
        "run_highlight": "#EA580C",
        "domain_text": "#334155",
        "pruned_text": "#DC2626",
    }

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Kakuro CSP Solver — AC-3 / GAC + Backtracking (MRV, DH, LCV)")
        self.root.configure(bg=self.COLORS["bg"])

        self.mono_font = "Menlo" if sys.platform == "darwin" else "Consolas"
        self.boards = {
            "Example 5x5": KakuroBoard.create_example_5x5(),
            "Complex 9x9": KakuroBoard.create_complex_9x9(),
        }
        self.current_board: KakuroBoard = self.boards["Complex 9x9"]
        self.solver_gen: Optional[Generator[SolverEvent, None, Optional[Dict[Coord, int]]]] = None
        self.current_event: Optional[SolverEvent] = None
        self.is_running = False
        self.after_id: Optional[str] = None
        self.step_count = 0

        self._build_ui()
        self._load_board("Complex 9x9")

    def _build_ui(self) -> None:
        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill=tk.X)

        ttk.Label(top_frame, text="Chọn bảng:").pack(side=tk.LEFT, padx=(0, 5))
        self.board_var = tk.StringVar(value="Complex 9x9")
        board_combo = ttk.Combobox(
            top_frame,
            textvariable=self.board_var,
            values=list(self.boards.keys()),
            state="readonly",
            width=15,
        )
        board_combo.pack(side=tk.LEFT, padx=5)
        board_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_board(self.board_var.get()))

        self.btn_play = ttk.Button(top_frame, text="▶ Chạy tự động", command=self.toggle_play)
        self.btn_play.pack(side=tk.LEFT, padx=4)

        ttk.Button(top_frame, text="⏭ Từng bước", command=self.step_once).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="⚡ Giải ngay", command=self.solve_instantly).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="↺ Đặt lại", command=self.reset_solver).pack(side=tk.LEFT, padx=4)
        ttk.Button(top_frame, text="📊 Benchmark", command=self.show_benchmark).pack(side=tk.LEFT, padx=10)

        ttk.Label(top_frame, text="Tốc độ (ms):").pack(side=tk.LEFT, padx=(10, 2))
        self.speed_var = tk.IntVar(value=80)
        ttk.Scale(
            top_frame, from_=5, to=500, variable=self.speed_var, orient=tk.HORIZONTAL, length=120
        ).pack(side=tk.LEFT, padx=4)

        main_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas_size = 585
        self.canvas = tk.Canvas(
            main_frame,
            width=self.canvas_size,
            height=self.canvas_size,
            bg="#FFFFFF",
            highlightthickness=1,
            highlightbackground="#94A3B8",
        )
        self.canvas.pack(side=tk.LEFT, padx=(0, 12), pady=5)

        right_frame = ttk.Frame(main_frame, width=360)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        stats_box = ttk.LabelFrame(right_frame, text="Thống kê tìm kiếm (Live Metrics)", padding=8)
        stats_box.pack(fill=tk.X, pady=(5, 8))
        self.stats_label = ttk.Label(stats_box, text="Sẵn sàng.", justify=tk.LEFT, font=(self.mono_font, 10))
        self.stats_label.pack(anchor=tk.W)

        legend_box = ttk.LabelFrame(right_frame, text="Chú thích màu trực quan hóa", padding=8)
        legend_box.pack(fill=tk.X, pady=(0, 8))
        legends = [
            (self.COLORS["prune_ac3_bg"], "Tỉa miền bằng AC-3 (Binary Alldiff)"),
            (self.COLORS["prune_gac_bg"], "Tỉa miền bằng GAC (Ràng buộc Tổng + Alldiff)"),
            (self.COLORS["select_bg"], "Chọn biến bằng MRV + Degree Heuristic"),
            (self.COLORS["assigned_bg"], "Đã gán giá trị (LCV / Nghiệm)"),
            (self.COLORS["conflict_bg"], "Phát hiện xung đột (Domain Wipeout)"),
            (self.COLORS["backtrack_bg"], "Quay lui (Backtracking & Khôi phục miền)"),
        ]
        for color, desc in legends:
            row = ttk.Frame(legend_box)
            row.pack(fill=tk.X, pady=1)
            swatch = tk.Canvas(
                row, width=16, height=16, bg=color, highlightthickness=1, highlightbackground="#64748B"
            )
            swatch.pack(side=tk.LEFT, padx=(0, 6))
            ttk.Label(row, text=desc).pack(side=tk.LEFT)

        log_box = ttk.LabelFrame(right_frame, text="Nhật ký quá trình giải (Execution Log)", padding=6)
        log_box.pack(fill=tk.BOTH, expand=True)
        self.log_text = tk.Text(
            log_box, width=44, height=18, font=(self.mono_font, 9), wrap=tk.WORD, state=tk.DISABLED
        )
        scrollbar = ttk.Scrollbar(log_box, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _load_board(self, board_key: str) -> None:
        self.stop_play()
        self.current_board = self.boards[board_key]
        self.reset_solver()

    def reset_solver(self) -> None:
        self.stop_play()
        self.step_count = 0
        solver = KakuroCSPSolver(self.current_board, use_propagation=True, use_mrv_dh=True, use_lcv=True)
        self.solver_gen = solver.solve_steps()
        self._clear_log()
        self.step_once()

    def stop_play(self) -> None:
        self.is_running = False
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        if hasattr(self, "btn_play"):
            self.btn_play.configure(text="▶ Chạy tự động")

    def toggle_play(self) -> None:
        if self.is_running:
            self.stop_play()
        else:
            self.is_running = True
            self.btn_play.configure(text="⏸ Tạm dừng")
            self._auto_loop()

    def _auto_loop(self) -> None:
        if not self.is_running:
            return
        has_more = self.step_once()
        if has_more and self.is_running:
            delay = max(5, int(self.speed_var.get()))
            self.after_id = self.root.after(delay, self._auto_loop)
        else:
            self.stop_play()

    def step_once(self) -> bool:
        if self.solver_gen is None:
            return False
        try:
            event = next(self.solver_gen)
            self.step_count += 1
            self.current_event = event
            self._render_board(event)
            self._append_log(f"#{self.step_count:03d} {event.message}")
            self._update_stats(event)
            if event.event_type in ("SOLVED", "FAILED"):
                self.solver_gen = None
                return False
            return True
        except StopIteration:
            self.solver_gen = None
            return False

    def solve_instantly(self) -> None:
        self.stop_play()
        solver = KakuroCSPSolver(self.current_board, use_propagation=True, use_mrv_dh=True, use_lcv=True)
        metrics = solver.solve()
        if metrics.solution:
            final_domains = {k: {v} for k, v in metrics.solution.items()}
            event = SolverEvent(
                event_type="SOLVED",
                message=(
                    f"Giải tức thời hoàn tất trong {metrics.elapsed_ms:.2f} ms! "
                    f"Hợp lệ: {'YES' if metrics.valid else 'NO'}."
                ),
                domains=final_domains,
                assignment=metrics.solution,
                stats={
                    "nodes": metrics.nodes_expanded,
                    "backtracks": metrics.backtracks,
                    "ac3_prunes": metrics.ac3_prunes,
                    "gac_prunes": metrics.gac_prunes,
                },
            )
            self.current_event = event
            self.solver_gen = None
            self._render_board(event)
            self._update_stats(event)
            self._append_log(event.message)
        else:
            messagebox.showerror("Thất bại", "Không tìm thấy nghiệm cho bảng hiện tại.")

    def show_benchmark(self) -> None:
        self.stop_play()
        report = BenchmarkRunner.run_suite(repeats=10)
        win = tk.Toplevel(self.root)
        win.title("Kết quả đánh giá bộ giải (Requirement 2)")
        txt = tk.Text(win, width=92, height=22, font=(self.mono_font, 10), padx=10, pady=10)
        txt.insert("1.0", report)
        txt.configure(state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True)

    def _clear_log(self) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _append_log(self, line: str) -> None:
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n")
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _update_stats(self, event: SolverEvent) -> None:
        s = event.stats
        total_dom = sum(len(d) for d in event.domains.values())
        init_dom = len(self.current_board.variables) * 9
        text = (
            f"Bước trực quan : {self.step_count}\n"
            f"Đã gán         : {len(event.assignment)} / {len(self.current_board.variables)} biến\n"
            f"Tổng miền còn  : {total_dom} / {init_dom} giá trị\n"
            f"Nút mở rộng    : {s.get('nodes', 0)}   | Backtrack : {s.get('backtracks', 0)}\n"
            f"Tỉa AC-3       : {s.get('ac3_prunes', 0)}   | Tỉa GAC   : {s.get('gac_prunes', 0)}"
        )
        self.stats_label.configure(text=text)

    def _render_board(self, event: SolverEvent) -> None:
        self.canvas.delete("all")
        b = self.current_board
        margin = 12
        cell_px = (self.canvas_size - 2 * margin) / max(b.rows, b.cols)

        for r in range(b.rows):
            for c in range(b.cols):
                x0 = margin + c * cell_px
                y0 = margin + r * cell_px
                x1 = x0 + cell_px
                y1 = y0 + cell_px
                cell = b.grid[r][c]

                if isinstance(cell, BlockCell):
                    self.canvas.create_rectangle(
                        x0, y0, x1, y1, fill=self.COLORS["block"], outline=self.COLORS["cell_border"]
                    )
                    self.canvas.create_line(x0, y0, x1, y1, fill="#94A3B8")

                elif isinstance(cell, ClueCell):
                    self.canvas.create_rectangle(
                        x0, y0, x1, y1, fill=self.COLORS["clue_bg"], outline=self.COLORS["cell_border"]
                    )
                    self.canvas.create_line(x0, y0, x1, y1, fill=self.COLORS["clue_line"], width=1.5)
                    clue_font = ("Helvetica", max(9, int(cell_px * 0.21)), "bold")
                    if cell.down_sum is not None:
                        self.canvas.create_text(
                            x0 + cell_px * 0.28,
                            y0 + cell_px * 0.72,
                            text=str(cell.down_sum),
                            fill=self.COLORS["clue_text"],
                            font=clue_font,
                        )
                    if cell.across_sum is not None:
                        self.canvas.create_text(
                            x0 + cell_px * 0.72,
                            y0 + cell_px * 0.28,
                            text=str(cell.across_sum),
                            fill=self.COLORS["clue_text"],
                            font=clue_font,
                        )

                elif isinstance(cell, VariableCell):
                    coord = (r, c)
                    bg = self.COLORS["cell_bg"]
                    if coord in event.assignment:
                        bg = self.COLORS["assigned_bg"]
                    if event.focus_cell == coord:
                        bg_map = {
                            "PRUNE_AC3": self.COLORS["prune_ac3_bg"],
                            "PRUNE_GAC": self.COLORS["prune_gac_bg"],
                            "SELECT_VAR": self.COLORS["select_bg"],
                            "CONFLICT": self.COLORS["conflict_bg"],
                            "BACKTRACK": self.COLORS["backtrack_bg"],
                        }
                        bg = bg_map.get(event.event_type, bg)

                    self.canvas.create_rectangle(
                        x0, y0, x1, y1, fill=bg, outline=self.COLORS["cell_border"]
                    )

                    if coord in event.assignment:
                        val_font = ("Helvetica", max(14, int(cell_px * 0.42)), "bold")
                        self.canvas.create_text(
                            (x0 + x1) / 2,
                            (y0 + y1) / 2,
                            text=str(event.assignment[coord]),
                            fill=self.COLORS["assigned_text"],
                            font=val_font,
                        )
                    else:
                        dom = event.domains.get(coord, set())
                        pruned = set(event.pruned_values) if event.focus_cell == coord else set()
                        sub_font = ("Helvetica", max(7, int(cell_px * 0.16)))
                        for d in range(1, 10):
                            dr = (d - 1) // 3
                            dc = (d - 1) % 3
                            px = x0 + (dc + 0.5) * (cell_px / 3)
                            py = y0 + (dr + 0.5) * (cell_px / 3)
                            if d in dom:
                                self.canvas.create_text(
                                    px, py, text=str(d), fill=self.COLORS["domain_text"], font=sub_font
                                )
                            elif d in pruned:
                                self.canvas.create_text(
                                    px, py, text=str(d), fill=self.COLORS["pruned_text"], font=sub_font
                                )

        if event.focus_run is not None:
            coords = event.focus_run.cells
            r0, c0 = coords[0]
            r1, c1 = coords[-1]
            rx0 = margin + c0 * cell_px + 2
            ry0 = margin + r0 * cell_px + 2
            rx1 = margin + (c1 + 1) * cell_px - 2
            ry1 = margin + (r1 + 1) * cell_px - 2
            self.canvas.create_rectangle(
                rx0, ry0, rx1, ry1, outline=self.COLORS["run_highlight"], width=3
            )