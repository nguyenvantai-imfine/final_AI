from typing import List, Optional


def is_valid_solution(queens: Optional[List[int]]) -> bool:
    """Kiểm tra nghiệm N-Queens hợp lệ cho cả SAT và Min-Conflicts."""
    if not queens:
        return False
    n = len(queens)
    if any(not isinstance(r, int) or r < 0 or r >= n for r in queens):
        return False
    if len(set(queens)) != n:  # Trùng hàng
        return False
    if len({r - c for c, r in enumerate(queens)}) != n:  # Trùng đường chéo chính
        return False
    if len({r + c for c, r in enumerate(queens)}) != n:  # Trùng đường chéo phụ
        return False
    return True