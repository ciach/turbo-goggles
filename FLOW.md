how my flow looks like now:

1. I provide a screenshot of the problem in png format
2. then I trigger "python ocr/ocr_extract.py {problem}.png --engine openai"
3. then I trigger "python splitter/md_splitter.py {problem}.md"
4. then I trigger "python algo_designer/designer.py {problem}.md --prompt poml/algo_designer.poml"
5. all above I have scripts done and ready
6. then I take content of file "{problem}.problem.md" and "{problem}.problem.design.md" and together in file file and I need to pass it to the GPT-5 thinking process
7. output should be a python file with the solution

