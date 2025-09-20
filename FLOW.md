how my flow looks like now: 
1. I provide a screenshot of the problem in png format. example: "day1.png"
2. "python3 ocr/ocr_extract.py day1.png --engine openai"
3. "python3 splitter/md_splitter.py day1.md"
4. "python3 algo_designer/designer.py day1.md --prompt poml/algo_designer.poml"
5. "python3 stack_ready.py day1"
6  "python3 generate_solution_poml.py --contex ready_for_development.md --mod
el gpt-5-mini-2025-08-07 --out solution.py --prompt poml/solver.poml"
7. "python3 optimize_solution_poml.py --prompt poml/optimizer.poml --context 
ready_for_development.md --in solution.py --model gpt-5-mini-2025-08-07 --out optimized_solution.py"
8. "python3 benchmark_solutions.py --from-main --number 20000 --repeats 5"

