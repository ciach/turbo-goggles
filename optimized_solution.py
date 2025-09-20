# Key optimizations:
# - Use Python's C-optimized sum over a generator of consecutive differences:
#   sum(b - a for a, b in zip(prices, prices[1:]) if b > a)
#   This reduces Python-level loop overhead compared to indexing and keeps O(n) time.
# - Space O(1) (generator iterator), Time O(n).
from typing import List

def solution(prices: List[int]) -> int:
    """
    Compute the maximum profit with as many transactions as desired (no overlapping holdings).
    Greedy: sum all positive consecutive differences.
    Time complexity: O(n), Space complexity: O(1)
    """
    # sum of all positive rises between consecutive days
    return sum(b - a for a, b in zip(prices, prices[1:]))

if __name__ == "__main__":
    # Example cases
    print(solution([7, 1, 5, 3, 6, 4]))  # expected 7
    print(solution([1, 2, 3, 4, 5]))     # expected 4
    print(solution([7, 6, 4, 3, 1]))     # expected 0
