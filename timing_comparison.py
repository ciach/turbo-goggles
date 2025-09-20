import time
import sys
import os

# Add current directory to path so we can import the modules
sys.path.insert(0, os.path.dirname(__file__))

# Import the three solutions
import day8a
import day8b
import day8c


def time_function(func, prices, iterations=10000):
    """Time a function by running it multiple times and returning average time per call."""
    start_time = time.perf_counter()
    for _ in range(iterations):
        func(prices)
    end_time = time.perf_counter()
    return (end_time - start_time) / iterations


def main():
    # Test data - use the larger example for more meaningful timing
    prices = [100, 180, 260, 310, 40, 535, 695]

    # Verify all functions produce the same result
    result_a = day8a.solution(prices)
    result_b = day8b.solution(prices)
    result_c = day8c.solution(prices)

    print(f"Results verification:")
    print(f"day8a.solution: {result_a}")
    print(f"day8b.solution: {result_b}")
    print(f"day8c.solution: {result_c}")
    print()

    # Time each function
    iterations = 100000  # Adjust based on your system

    print(
        f"Timing with {iterations} iterations on prices with {len(prices)} elements..."
    )

    time_a = time_function(day8a.solution, prices, iterations)
    time_b = time_function(day8b.solution, prices, iterations)
    time_c = time_function(day8c.solution, prices, iterations)

    print("\nResults:")
    print(f"day8a.solution: {time_a:.10f} seconds per call")
    print(f"day8b.solution: {time_b:.10f} seconds per call")
    print(f"day8c.solution: {time_c:.10f} seconds per call")

    # Find the fastest
    times = [("day8a", time_a), ("day8b", time_b), ("day8c", time_c)]
    fastest = min(times, key=lambda x: x[1])
    slowest = max(times, key=lambda x: x[1])

    print("\nComparison:")
    print(
        f"{fastest[0]} is fastest ({fastest[1]*1e6:.2f}μs) vs {slowest[0]} ({slowest[1]*1e6:.2f}μs)"
    )


if __name__ == "__main__":
    main()
