import os
from typing import Dict, List, Optional, Tuple
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.image as mpimg
from matplotlib.animation import FuncAnimation, PillowWriter


class BoardRenderer:
    MAX_ANIMATION_N = 12

    def __init__(self, queen_img_name: str = "queen.png"):
        self.queen_img = None
        current_dir = os.path.dirname(os.path.abspath(__file__))
        img_path = os.path.join(current_dir, queen_img_name)
        if os.path.exists(img_path):
            self.queen_img = mpimg.imread(img_path)

    @staticmethod
    def _get_conflicted_cols(queens: List[int]) -> set:
        """Xác định các cột có quân hậu đang bị xung đột để tô đỏ."""
        n = len(queens)
        conflicted = set()
        for c1 in range(n):
            r1 = queens[c1]
            if r1 is None or r1 < 0:
                continue
            for c2 in range(c1 + 1, n):
                r2 = queens[c2]
                if r2 is None or r2 < 0:
                    continue
                if r1 == r2 or abs(r1 - r2) == abs(c1 - c2):
                    conflicted.add(c1)
                    conflicted.add(c2)
        return conflicted

    def _draw_board(
        self,
        ax,
        queens: List[int],
        title: str = "",
        moved_col: int = -1,
        highlight_conflicts: bool = False,
    ):
        n = len(queens)
        ax.clear()
        ax.set_xlim(0, n)
        ax.set_ylim(0, n)
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.set_xticks(range(n))
        ax.set_yticks(range(n))
        ax.set_title(title, fontsize=11, fontweight="bold")

        conflicted_cols = self._get_conflicted_cols(queens) if highlight_conflicts else set()

        # Vẽ ô bàn cờ
        for r in range(n):
            for c in range(n):
                color = "#F0D9B5" if (r + c) % 2 == 0 else "#B58863"
                if c == moved_col and queens[c] == r:
                    color = "#A5D6A7"  # Xanh lá nhẹ cho ô vừa di chuyển tới
                elif c == moved_col:
                    color = "#FFF59D"  # Vàng nhạt cho cột vừa thao tác
                ax.add_patch(patches.Rectangle((c, r), 1, 1, facecolor=color))

        # Vẽ quân hậu
        for c, r in enumerate(queens):
            if r is None or not (0 <= r < n):
                continue
            is_conf = c in conflicted_cols
            if is_conf:
                # Viền/nền đỏ cho quân đang bị xung đột
                ax.add_patch(
                    patches.Rectangle((c + 0.04, r + 0.04), 0.92, 0.92, facecolor="#EF5350", alpha=0.65, zorder=2)
                )

            if self.queen_img is not None:
                ax.imshow(self.queen_img, extent=[c + 0.1, c + 0.9, r + 0.9, r + 0.1], zorder=3)
            else:
                # Fallback khi không có file queen.png
                face = "#C62828" if is_conf else "#1E88E5"
                ax.add_patch(patches.Circle((c + 0.5, r + 0.5), 0.35, facecolor=face, edgecolor="black", zorder=3))
                ax.text(
                    c + 0.5, r + 0.5, "♕",
                    color="white", ha="center", va="center",
                    fontsize=max(10, 140 // n), fontweight="bold", zorder=4,
                )

    def render_static(
        self,
        queens: List[int],
        title: str = "N-Queens Solution",
        save_path: Optional[str] = None,
        show: bool = True,
    ):
        """Hiển thị hoặc lưu ảnh tĩnh nghiệm (ví dụ nghiệm SAT cho N = 8)."""
        fig, ax = plt.subplots(figsize=(6, 6))
        self._draw_board(ax, queens, title=title, highlight_conflicts=True)
        plt.tight_layout()
        if save_path:
            os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)
            plt.savefig(save_path, dpi=150)
            print(f"Đã lưu ảnh tĩnh tại: {save_path}")
        if show:
            plt.show()
        else:
            plt.close(fig)

    def animate_min_conflicts(
        self,
        history: List[Tuple[int, List[int], int, int]],
        method_name: str = "Min-Conflicts",
        delay_ms: int = 500,
        save_gif: Optional[str] = None,
        show: bool = True,
    ):
        """Hiển thị hoặc xuất GIF từng bước Min-Conflicts (giới hạn N <= 12)."""
        n = len(history[0][1])
        if n > self.MAX_ANIMATION_N:
            print(f"N = {n} > {self.MAX_ANIMATION_N}: Bỏ qua animation bàn cờ, hãy dùng đồ thị xung đột.")
            return

        fig, ax = plt.subplots(figsize=(6, 6))

        def update(frame_idx):
            step, state, moved_col, total_conf = history[frame_idx]
            title = f"{method_name} | Bước {step} | Tổng xung đột: {total_conf}"
            self._draw_board(ax, state, title=title, moved_col=moved_col, highlight_conflicts=True)

        anim = FuncAnimation(fig, update, frames=len(history), interval=delay_ms, repeat=False)

        if save_gif:
            os.makedirs(os.path.dirname(save_gif) or ".", exist_ok=True)
            anim.save(save_gif, writer=PillowWriter(fps=max(1, 1000 // delay_ms)))
            print(f"Đã lưu GIF tại: {save_gif}")
        if show:
            plt.show()
        else:
            plt.close(fig)

    def animate_side_by_side(
        self,
        hist_left: List[Tuple[int, List[int], int, int]],
        hist_right: List[Tuple[int, List[int], int, int]],
        title_left: str = "Standard",
        title_right: str = "Max-Conflicts",
        delay_ms: int = 500,
        save_gif: Optional[str] = None,
        show: bool = True,
    ):
        """Hiển thị 2 thuật toán chạy cạnh nhau từ cùng trạng thái ban đầu."""
        n = len(hist_left[0][1])
        if n > self.MAX_ANIMATION_N:
            print(f"N = {n} > {self.MAX_ANIMATION_N}: Quá lớn để hiển thị song song.")
            return

        max_frames = max(len(hist_left), len(hist_right))
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 5.5))

        def update(i):
            s1, st1, m1, c1 = hist_left[min(i, len(hist_left) - 1)]
            s2, st2, m2, c2 = hist_right[min(i, len(hist_right) - 1)]
            self._draw_board(ax1, st1, f"{title_left} | Bước {s1} | Xung đột: {c1}", m1, True)
            self._draw_board(ax2, st2, f"{title_right} | Bước {s2} | Xung đột: {c2}", m2, True)

        anim = FuncAnimation(fig, update, frames=max_frames, interval=delay_ms, repeat=False)
        plt.tight_layout()
        if save_gif:
            os.makedirs(os.path.dirname(save_gif) or ".", exist_ok=True)
            anim.save(save_gif, writer=PillowWriter(fps=max(1, 1000 // delay_ms)))
            print(f"Đã lưu GIF so sánh tại: {save_gif}")
        if show:
            plt.show()
        else:
            plt.close(fig)

    def plot_conflicts_curve(
        self,
        histories: Dict[str, List[Tuple[int, List[int], int, int]]],
        n: int,
        save_path: Optional[str] = None,
        show: bool = True,
    ):
        """Vẽ đồ thị tổng số xung đột theo bước lặp."""
        fig, ax = plt.subplots(figsize=(7, 4.5))
        for label, hist in histories.items():
            steps = [h[0] for h in hist]
            confs = [h[3] for h in hist]
            ax.plot(steps, confs, marker="o", markersize=3, linewidth=1.8, label=label)

        ax.set_title(f"Đường giảm tổng xung đột theo bước (N = {n})", fontweight="bold")
        ax.set_xlabel("Bước lặp (Step)")
        ax.set_ylabel("Tổng số cặp xung đột")
        ax.grid(True, linestyle="--", alpha=0.5)
        ax.legend()
        plt.tight_layout()

        if save_path:
            os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)
            plt.savefig(save_path, dpi=150)
            print(f"Đã lưu đồ thị xung đột tại: {save_path}")
        if show:
            plt.show()
        else:
            plt.close(fig)