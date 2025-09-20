from typing import List

def solution(prices: List[int]) -> int:
    """
    Compute the maximum profit with as many transactions as desired (no overlapping holdings).
    Greedy: sum all positive consecutive differences.
    Time complexity: O(n), Space complexity: O(1)
    """
    if not prices or len(prices) < 2:
        return 0
    profit = 0
    for i in range(1, len(prices)):
        diff = prices[i] - prices[i - 1]
        if diff > 0:
            profit += diff
    return profit

if __name__ == "__main__":
    # Example cases
    print(solution([7, 1, 5, 3, 6, 4]))  # expected 7
    print(solution([1, 2, 3, 4, 5]))     # expected 4
    print(solution([7, 6, 4, 3, 1]))     # expected 0
